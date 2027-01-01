"""
Tests for touchdown post text.
"""

from src import utils
from src.data.game_data import GameData
from src.data.highlight import MAX_LENGTH, Highlight, article
from src.data.touchdown import Touchdown
from test.fixtures import AWAY_ID, HOME_ID, scoring_play, summary


def post_for(text : str, team_id : str = HOME_ID, quarter : int = 1, clock : str = "8:47") -> str:
    """
    Return the post for a touchdown with the given play text.
    """
    game_data = GameData(summary([]))
    play      = scoring_play("1", text, team_id, 21, 10, quarter, clock)
    touchdown = Touchdown(play)
    post      = Highlight(game_data, touchdown).get_post()
    assert post is not None
    return post


def test_passing_post() -> None:
    """
    Check the full post for a passing touchdown.
    """
    assert post_for("Luther Burden III 8 Yd pass from Case Keenum (Cairo Santos Kick)") == (
        "Chicago touchdown!\n"
        "\n"
        "Case Keenum throws an 8-yard TD pass to Luther Burden III "
        "with 8:47 left in the 1st quarter.\n"
        "\n"
        "PHI: 10 | CHI: 21\n"
        "\n"
        "#PHIvsCHI #FlyEaglesFly #DaBears\n"
    )


def test_rushing_post() -> None:
    """
    Check the post for a rushing touchdown on the last play of a quarter.
    """
    post = post_for("Jalen Hurts 1 Yd Rush (Jake Elliott Kick)", AWAY_ID, 2, "0:00")
    assert post.startswith("Philadelphia touchdown!\n\n"
                           "Jalen Hurts runs it in from 1 yard out "
                           "as time expired in the 2nd quarter.\n")
    assert "PHI: 10 | CHI: 21" in post


def test_return_post() -> None:
    """
    Check the post for an interception return.
    """
    post = post_for("Josiah Trotter 38 Yd Interception Return (Chase McLaughlin Kick)")
    assert "Josiah Trotter scores on a 38-yard interception return with 8:47" in post


def test_unknown_post_uses_play_text() -> None:
    """
    Check that a play that could not be parsed is posted with ESPN's own text.
    """
    post = post_for("Brock Purdy complete pass to Mike Evans for 2 yards, lateral to "
                    "Deebo Samuel for 80 yards (Eddy Pineiro Kick)")
    assert ("Brock Purdy complete pass to Mike Evans for 2 yards, lateral to Deebo Samuel "
            "for 80 yards with 8:47 left in the 1st quarter.") in post


def test_score_line_is_duplicate_key() -> None:
    """
    Check that the score line is what identifies a post as a duplicate.
    """
    post = post_for("Jalen Hurts 1 Yd Rush (Jake Elliott Kick)", AWAY_ID)
    assert utils.strip_text(post) == "PHI: 10 | CHI: 21"


def test_long_post_drops_team_hashtags() -> None:
    """
    Check that a post that is too long only keeps the game's hashtag.
    """
    post = post_for("Christopher Alexander Montgomery-Longname-Smithson III 88 Yd pass from "
                    "Bartholomew Montgomery-Fitzgerald-Wellington-Ashby Jr. (Cairo Santos Kick)",
                    quarter=6)
    assert len(post) <= MAX_LENGTH
    assert post.endswith("#PHIvsCHI\n")


def test_article() -> None:
    """
    Check that "an" is used for numbers that start with a vowel sound.
    """
    assert article(8) == "an"
    assert article(11) == "an"
    assert article(18) == "an"
    assert article(80) == "an"
    assert article(1) == "a"
    assert article(28) == "a"


def test_end_zone_recovery_post() -> None:
    """
    Check the post for a fumble recovered in the end zone, which has no yards.
    """
    post = post_for("Will Anderson Jr. Fumble Recovery in End Zone (Brandon Aubrey Kick)")
    assert ("Will Anderson Jr. scores on a fumble recovery in the end zone "
            "with 8:47 left in the 1st quarter.") in post
