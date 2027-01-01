"""
Unit tests for GameThread.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from src import game_thread
from src.game_thread import GameThread
from test.fixtures import summary

LIVE  = summary([])
FINAL = summary([], state="post")


@pytest.fixture(name="espn", autouse=True)
def _espn():
    """
    Replace ESPN with a fake that returns a live game, and skip the waiting.
    """
    with patch.object(game_thread, "espn") as espn, patch.object(game_thread, "pause"), \
         patch.object(game_thread, "POST_GAME_PARSE_MINUTES", 0):
        espn.get_summary.return_value = LIVE
        yield espn


@pytest.fixture(name="thread")
def _thread():
    """
    Return a game thread with a fake parser.
    """
    thread = GameThread("1", MagicMock())
    thread.parser = MagicMock()
    return thread


def test_game_is_followed_until_it_ends(thread, espn):
    """
    Check that a game is read until it ends, even if some data is missing.
    """
    espn.get_summary.side_effect = [LIVE, None, FINAL]
    assert not thread.is_game_over()
    thread.run()
    assert [call.args[0] for call in thread.parser.parse.call_args_list] == [LIVE, FINAL]
    assert thread.is_game_over() and thread.is_complete


def test_parse_error_does_not_end_game_coverage(thread, espn):
    """
    Check that an error while reading a game does not stop the bot from following it.
    """
    espn.get_summary.side_effect = [LIVE, LIVE, FINAL]
    thread.parser.parse.side_effect = [KeyError("plays"), None, KeyError("plays")]
    thread.run()
    assert thread.parser.parse.call_count == 3
    assert thread.is_complete


def test_last_data_time_only_changes_when_there_is_data(thread, espn):
    """
    Check that the time of the last data is only updated when ESPN returns some.
    """
    espn.get_summary.side_effect = [None, LIVE]
    thread._parse() # pylint: disable=protected-access
    assert thread.last_data_at is None
    thread._parse() # pylint: disable=protected-access
    assert thread.last_data_at is not None


def test_late_clips_are_looked_for_after_the_game(thread, espn):
    """
    Check that the bot keeps looking for clips for a while after the game.
    """
    espn.get_summary.return_value = FINAL
    clock = [datetime(2026, 12, 27, 21, 0, tzinfo=timezone.utc)]

    def advance(seconds) -> None:
        """
        Move the fake clock forward instead of waiting.
        """
        clock[0] += timedelta(seconds=seconds)

    with patch.object(game_thread, "datetime") as fake, \
         patch.object(game_thread, "POST_GAME_PARSE_MINUTES", 1):
        fake.now.side_effect = lambda *_: clock[0]
        game_thread.pause.seconds.side_effect = advance # type: ignore[attr-defined]
        thread.run()
    assert thread.parser.parse.call_count == 1 + 60 / game_thread.POLL_SECONDS


def test_missing_game_data_is_not_tracked(espn):
    """
    Check that a game that cannot be loaded ends without being marked as complete.
    """
    espn.get_summary.return_value = None
    thread = GameThread("1", MagicMock())
    thread.run()
    assert thread.has_started() and thread.is_game_over()
    assert not thread.is_complete


def test_has_started_follows_the_scheduled_time(thread):
    """
    Check that a game counts as started once its scheduled time has passed.
    """
    for hours, started in ((1, False), (-1, True)):
        thread.game_data = MagicMock(date=datetime.now(timezone.utc) + timedelta(hours=hours))
        assert thread.has_started() is started
