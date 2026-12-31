"""
This module defines the enumeration for game states.
"""

from enum import Enum
from typing import Any, Dict

class GameState(Enum):
    """
    Enumerated type capturing the possible states of a game.
    """
    FUTURE = 1
    LIVE   = 2
    FINAL  = 3

game_state_lookup : Dict[str, GameState] = {
    "pre":  GameState.FUTURE,
    "in":   GameState.LIVE,
    "post": GameState.FINAL,
}


def parse_game_state(summary : Any) -> GameState:
    """
    Return the game state from the given ESPN summary JSON.
    """
    try:
        state : str = summary["header"]["competitions"][0]["status"]["type"]["state"]
    except (KeyError, IndexError, TypeError):
        return GameState.FUTURE
    return game_state_lookup.get(state, GameState.FUTURE)
