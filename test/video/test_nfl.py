"""
Tests for matching touchdowns to NFL.com highlight videos. NFL.com is mocked with a trimmed copy
of a real game page (Steelers at Browns, 2026 week 4).
"""

import os
from unittest.mock import MagicMock, patch

import pytest
import requests

from src.data.game_data import GameData
from src.data.touchdown import Touchdown
from src.video.nfl import NflVideoSource, game_page_url, parse_game_page, play_number, team_slug
from test.fixtures import HOME_ID, scoring_play, summary

PAGE_FILE = os.path.join(os.path.dirname(__file__), "steelers-at-browns-2026-reg-4.html")
with open(PAGE_FILE, encoding="utf-8") as page_file:
    PAGE = page_file.read()

GAME_DATA = GameData(summary([]))
GAME_PAGE = "https://www.nfl.com/games/eagles-at-bears-2026-reg-3"
VIDEOS    = "https://www.nfl.com/videos/"

# The touchdowns in the game, by NFL play number, and the clip of each.
TOUCHDOWN_CLIPS = {
    "675":  "roman-wilson-s-nifty-12-yard-td-caps-off-steelers-12-minute-drive-to-open-tnf",
    "1085": "mclaughlin-breaks-multiple-tackles-on-impressive-28-yard-td-run",
    "1356": "judkins-lowers-his-shoulder-for-the-browns-second-unanswered-td-of-the-half",
    "1986": "deshaun-watson-s-passing-td-locates-harold-fannin-jr-against-steelers",
    "3552": "rodgers-makes-perfect-throw-on-the-run-to-darnell-washington-for-21-yard-td",
    "4353": "rodgers-and-freiermuth-connect-for-3-yard-scoring-strike-to-get-steelers-within-2",
}


def touchdown(play : str) -> Touchdown:
    play_id = GAME_DATA.id + play
    return Touchdown(scoring_play(play_id, "A 1 Yd Rush (B Kick)", HOME_ID, 7, 0))


def page_response(status : int = 200, text : str = PAGE) -> MagicMock:
    mock = MagicMock()
    mock.status_code = status
    mock.ok = status < 400
    mock.text = text
    return mock


@pytest.fixture(name="get")
def fixture_get():
    with patch("src.video.nfl.requests.get", return_value=page_response()) as get:
        yield get


def test_parse_game_page() -> None:
    videos = parse_game_page(PAGE)
    assert len(videos) == 25
    in_game = {v["playIds"][0]: v["slug"] for v in videos if v["clipType"] == "In Game Highlight"}
    for play, slug in TOUCHDOWN_CLIPS.items():
        assert in_game[play] == slug


def test_parse_page_without_clips() -> None:
    assert not parse_game_page("<html>nothing here</html>")
    assert not parse_game_page('<script>self.__next_f.push([1,"broken</script>')


def test_play_number() -> None:
    assert play_number(GAME_DATA, touchdown("1085")) == "1085"
    assert play_number(GAME_DATA, touchdown("0675")) == "675"
    other = Touchdown(scoring_play("999", "A 1 Yd Rush", HOME_ID, 7, 0))
    assert play_number(GAME_DATA, other) is None


def test_game_page_url() -> None:
    assert game_page_url(GAME_DATA) == GAME_PAGE
    assert game_page_url(GameData(summary([], season_type=3))) == \
        "https://www.nfl.com/games/eagles-at-bears-2026-post-3"
    assert game_page_url(GameData(summary([], season_type=4))) is None


def test_team_slug() -> None:
    team = MagicMock()
    team.team_name = "49ers"
    assert team_slug(team) == "49ers"
    team.team_name = "Football Team"
    assert team_slug(team) == "football-team"


def test_matches_every_touchdown_by_play_id(get) -> None:
    source = NflVideoSource()
    for play, slug in TOUCHDOWN_CLIPS.items():
        assert source.find(GAME_DATA, touchdown(play)) == VIDEOS + slug
    assert get.call_args.args[0] == GAME_PAGE


def test_clip_is_claimed_once(get) -> None:
    source = NflVideoSource()
    assert source.find(GAME_DATA, touchdown("1085")) is not None
    assert source.find(GAME_DATA, touchdown("1085")) is None
    assert get.call_count == 1


def test_prefers_in_game_highlight() -> None:
    source = NflVideoSource()
    source.last_listed[GAME_PAGE] = float("inf")
    source.videos[GAME_PAGE] = [
        {"id": "recap", "slug": "recap", "playIds": ["675", "1085"], "clipType": "Player Highlight"},
        {"id": "td", "slug": "td", "playIds": ["1085"], "clipType": "In Game Highlight"},
    ]
    assert source.find(GAME_DATA, touchdown("1085")) == VIDEOS + "td"
    assert source.find(GAME_DATA, touchdown("1085")) == VIDEOS + "recap"


def test_no_clip_yet(get) -> None:
    assert NflVideoSource().find(GAME_DATA, touchdown("9999")) is None
    assert get.call_count == 1


def test_page_is_fetched_at_most_every_interval(get) -> None:
    source = NflVideoSource()
    source.find(GAME_DATA, touchdown("9999"))
    source.find(GAME_DATA, touchdown("9999"))
    assert get.call_count == 1


@pytest.mark.parametrize("failure", [page_response(503), page_response(text="<html></html>")])
def test_failed_fetch_keeps_previous_clips(get, failure) -> None:
    source = NflVideoSource()
    source.find(GAME_DATA, touchdown("9999"))

    get.return_value = failure
    source.last_listed.clear()
    assert source.find(GAME_DATA, touchdown("1085")) == VIDEOS + TOUCHDOWN_CLIPS["1085"]
    assert get.call_count == 2


def test_network_error(get) -> None:
    get.side_effect = requests.exceptions.ConnectionError("down")
    assert NflVideoSource().find(GAME_DATA, touchdown("1085")) is None
