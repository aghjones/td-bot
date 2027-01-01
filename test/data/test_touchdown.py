"""
Tests for parsing ESPN scoring plays into touchdowns.
"""

import pytest

from src.data.touchdown import Kind, Touchdown, ordinal, parse_touchdowns, strip_extra_point
from test.fixtures import AWAY_ID, HOME_ID, scoring_play, summary


def make(text : str, quarter : int = 1, clock : str = "8:47") -> Touchdown:
    """
    Return a touchdown with the given play text.
    """
    return Touchdown(scoring_play("1", text, HOME_ID, 7, 0, quarter, clock))


def test_passing_touchdown() -> None:
    """
    Check that the receiver, passer and yards are read from a passing touchdown.
    """
    touchdown = make("Luther Burden III 8 Yd pass from Case Keenum (Cairo Santos Kick)")
    assert touchdown.kind == Kind.PASSING
    assert touchdown.player == "Luther Burden III"
    assert touchdown.passer == "Case Keenum"
    assert touchdown.yards == 8
    assert touchdown.players == ["Luther Burden III", "Case Keenum"]


def test_rushing_touchdown() -> None:
    """
    Check that the player and yards are read from a rushing touchdown.
    """
    touchdown = make("Jalen Hurts 1 Yd Rush (Jake Elliott Kick)")
    assert touchdown.kind == Kind.RUSHING
    assert touchdown.player == "Jalen Hurts"
    assert touchdown.passer is None
    assert touchdown.yards == 1


def test_return_touchdown() -> None:
    """
    Check that the player, yards and type of play are read from an interception return.
    """
    touchdown = make("T.J. Watt 35 Yd Interception Return (Chris Boswell Kick)")
    assert touchdown.kind == Kind.OTHER
    assert touchdown.player == "T.J. Watt"
    assert touchdown.play_name == "interception return"
    assert touchdown.yards == 35


def test_failed_extra_point_and_two_point_conversion_are_ignored() -> None:
    """
    Check that the extra point or two-point conversion does not affect the touchdown's details.
    """
    failed = make("Kain Medrano 50 Yd Interception Return (Drew Stevens PAT Failed)")
    assert failed.player == "Kain Medrano"
    two_point = make("Pat Freiermuth 3 Yd pass from Aaron Rodgers "
                     "(Aaron Rodgers Run for Two-Point Conversion)")
    assert two_point.kind == Kind.PASSING
    assert two_point.passer == "Aaron Rodgers"


def test_extra_point_not_yet_attempted() -> None:
    """
    Check that a touchdown is read correctly before the extra point is attempted.
    """
    touchdown = make("Luther Burden III 8 Yd pass from Case Keenum")
    assert touchdown.kind == Kind.PASSING
    assert touchdown.passer == "Case Keenum"


def test_unparseable_play_is_unknown() -> None:
    """
    Check that a play in an unexpected format is marked as unknown.
    """
    touchdown = make("Brock Purdy complete pass to Mike Evans for 2 yards, lateral to "
                     "Deebo Samuel for 80 yards (Eddy Pineiro Kick)")
    assert touchdown.kind == Kind.UNKNOWN
    assert touchdown.player is None


def test_strip_extra_point() -> None:
    """
    Check that the extra point is removed from the play text.
    """
    assert strip_extra_point("A 1 Yd Rush (B Kick)") == "A 1 Yd Rush"
    assert strip_extra_point("A 1 Yd Rush") == "A 1 Yd Rush"


@pytest.mark.parametrize("number, expected", [
    (1, "1st"), (2, "2nd"), (3, "3rd"), (4, "4th"), (11, "11th"), (12, "12th"), (21, "21st"),
])
def test_ordinal(number : int, expected : str) -> None:
    """
    Check that numbers are written as 1st, 2nd, 3rd and so on.
    """
    assert ordinal(number) == expected


@pytest.mark.parametrize("quarter, clock, expected", [
    (1, "8:47", "with 8:47 left in the 1st quarter"),
    (4, "0:12", "with 0:12 left in the 4th quarter"),
    (2, "0:00", "as time expired in the 2nd quarter"),
    (5, "5:04", "with 5:04 left in overtime"),
    (6, "1:00", "with 1:00 left in the 2nd overtime"),
])
def test_time_string(quarter : int, clock : str, expected : str) -> None:
    """
    Check how the time left in each quarter is written.
    """
    assert make("A 1 Yd Rush", quarter, clock).time_string == expected


def test_scores_come_from_play_and_include_conversion() -> None:
    """
    Check that field goals are ignored and that each touchdown has the score from its own play.
    """
    plays = [
        scoring_play("1", "A 8 Yd pass from B (C Kick)", HOME_ID, 7, 0),
        scoring_play("2", "C 29 Yd Field Goal", HOME_ID, 10, 0,
                     scoring_type="field-goal", type_text="Field Goal Good"),
        scoring_play("3", "D 1 Yd Rush (E Kick)", AWAY_ID, 10, 7),
        scoring_play("4", "F 1 Yd Rush (Two-Point Conversion Failed)", HOME_ID, 16, 7),
    ]
    touchdowns = parse_touchdowns(summary(plays))

    assert [t.id for t in touchdowns] == ["1", "3", "4"]
    assert [(t.home_score, t.away_score) for t in touchdowns] == [(7, 0), (10, 7), (16, 7)]


def test_malformed_plays_are_skipped() -> None:
    """
    Check that a play with missing details does not stop the others from being read.
    """
    plays = [
        {"id": "bad", "scoringType": {"name": "touchdown"}},
        scoring_play("1", "A 1 Yd Rush (B Kick)", AWAY_ID, 0, 7),
    ]
    touchdowns = parse_touchdowns(summary(plays))
    assert [(t.id, t.away_score) for t in touchdowns] == [("1", 7)]


def test_equality_tracks_corrections() -> None:
    """
    Check that a corrected player or score makes a touchdown different.
    """
    original  = make("A 1 Yd Rush (B Kick)")
    corrected = make("C 1 Yd Rush (B Kick)")
    assert original == make("A 1 Yd Rush (B Kick)")
    assert original != corrected

    with_conversion = Touchdown(scoring_play("1", "A 1 Yd Rush (B Kick)", HOME_ID, 7, 0))
    without = Touchdown(scoring_play("1", "A 1 Yd Rush (B Kick)", HOME_ID, 6, 0))
    assert with_conversion != without


@pytest.mark.parametrize("text, type_text, player, yards, play", [
    ("Antonio Gibson 90 Yd Kickoff Return (Andy Borregales Kick)", "Kickoff Return Touchdown",
     "Antonio Gibson", 90, "kickoff return"),
    ("Malik Washington 74 Yd Punt Return (Riley Patterson Kick)", "Punt Return Touchdown",
     "Malik Washington", 74, "punt return"),
    ("Sydney Brown 35 yd. return of blocked punt (J.Elliott kick)", "Blocked Punt Touchdown",
     "Sydney Brown", 35, "blocked punt return"),
    ("Jared Verse 76 Yd Return of Blocked Field Goal (Harrison Mevis Kick)",
     "Blocked Field Goal Touchdown", "Jared Verse", 76, "blocked field goal return"),
    ("Blocked Kick Recovered by Jordan Davis (PHI) Jordan Davis 61 Yd Touchown Return",
     "Blocked Field Goal", "Jordan Davis", 61, "blocked field goal return"),
    ("DeMarcus Lawrence 34 Yd Fumble Recovery by Tyrice Knight For 34 Yd Loss (Jason Myers Kick)",
     "Sack Opp Fumble Recovery", "DeMarcus Lawrence", 34, "fumble return"),
])
def test_return_touchdowns(text : str, type_text : str, player : str, yards : int,
                           play : str) -> None:
    """
    Check the details read from each kind of return touchdown.
    """
    touchdown = Touchdown(scoring_play("1", text, HOME_ID, 7, 0, type_text=type_text))
    assert (touchdown.kind, touchdown.player, touchdown.yards, touchdown.play_name) == \
        (Kind.OTHER, player, yards, play)


@pytest.mark.parametrize("text, player, play", [
    ("Will Anderson Jr. Fumble Recovery in End Zone (Two-Point Pass Conversion Failed)",
     "Will Anderson Jr.", "fumble recovery"),
    ("Marshawn Kneeland Blocked Punt Recovery in End Zone (Brandon Aubrey Kick)",
     "Marshawn Kneeland", "blocked punt recovery"),
])
def test_end_zone_recoveries(text : str, player : str, play : str) -> None:
    """
    Check the details read from each kind of end zone recovery.
    """
    touchdown = make(text)
    assert (touchdown.kind, touchdown.player, touchdown.yards, touchdown.play_name) == \
        (Kind.END_ZONE, player, None, play)
