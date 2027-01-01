"""
Tests for parsing static game data and game state.
"""

from src.data.game_data import parse_game_data
from src.data.game_state import GameState, parse_game_state
from test.fixtures import AWAY_ID, HOME_ID, summary


def test_parse_game_data() -> None:
    """
    Check that the teams, hashtags and ID are read from a game summary.
    """
    game_data = parse_game_data(summary([]))
    assert game_data is not None
    assert game_data.id == "401872963"
    assert game_data.home.abbreviation == "CHI"
    assert game_data.away.full_name == "Philadelphia Eagles"
    assert game_data.hashtags == "#PHIvsCHI #FlyEaglesFly #DaBears"
    assert game_data.is_home(HOME_ID)
    assert game_data.get_team(AWAY_ID) is game_data.away
    assert game_data.get_team("999") is None
    assert not game_data.is_playoffs


def test_playoffs() -> None:
    """
    Check that a postseason game is recognized.
    """
    game_data = parse_game_data(summary([], season_type=3))
    assert game_data is not None and game_data.is_playoffs


def test_invalid_game_data() -> None:
    """
    Check that missing or incomplete data returns None.
    """
    assert parse_game_data(None) is None
    assert parse_game_data({"header": {}}) is None


def test_game_state() -> None:
    """
    Check that ESPN's game states are recognized, and that missing data counts as a future game.
    """
    assert parse_game_state(summary([], state="pre")) == GameState.FUTURE
    assert parse_game_state(summary([], state="in")) == GameState.LIVE
    assert parse_game_state(summary([], state="post")) == GameState.FINAL
    assert parse_game_state({}) == GameState.FUTURE
