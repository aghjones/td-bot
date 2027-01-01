"""
Unit tests for the CheckGameStatus command.
"""

from unittest.mock import MagicMock, patch

import pytest

from src.command.check_game_status import CheckGameStatus


@pytest.mark.parametrize("games_over,stops", [
    ([], False), ([False], False), ([True, False], False), ([True, True], True)])
def test_queue_stops_once_every_game_is_over(games_over, stops):
    """
    Check that the command queue is only stopped once every game is over.
    """
    threads = [MagicMock() for _ in games_over]
    for thread, over in zip(threads, games_over):
        thread.is_game_over.return_value = over
    with patch("src.command.check_game_status.command_queue") as queue:
        CheckGameStatus(threads).execute()
    assert queue.stop.called is stops
