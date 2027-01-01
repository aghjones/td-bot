"""
Tests for the NFL schedule and the ESPN API.
"""

from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest
import requests

from src import schedule
from src.parser import espn

DATE = datetime(2026, 12, 27)


@pytest.fixture(name="get")
def _get():
    """
    Replace the requests to ESPN with a fake, and skip the waiting.
    """
    with patch("src.parser.espn.requests.get") as get, patch("src.parser.espn.time.sleep"):
        yield get


def _response(content=b"{}", ok=True):
    """
    Return a fake response from ESPN.
    """
    return MagicMock(ok=ok, status_code=200 if ok else 500, content=content)


def test_games_for_date(get):
    """
    Check that the IDs of a day's games are returned.
    """
    get.return_value = _response(b'{"events": [{"id": 1}, {"id": "2"}]}')
    assert schedule.get_games_for_date(DATE) == ["1", "2"]
    assert get.call_args.kwargs["params"] == {"dates": "20261227"}
    assert schedule.get_todays_games() == ["1", "2"]


@pytest.mark.parametrize("content,games", [(b"{}", []), (b'{"events": [{}]}', None)])
def test_missing_games(get, content, games):
    """
    Check what is returned when ESPN's schedule has no games or is invalid.
    """
    get.return_value = _response(content)
    assert schedule.get_games_for_date(DATE) == games


@pytest.mark.parametrize("problem", [
    requests.exceptions.Timeout("x"), requests.exceptions.ConnectionError("x"),
    _response(ok=False), _response(b"not json"), _response(b"\xff")])
def test_failed_requests_are_retried(get, problem):
    """
    Check that a failed request is tried again, up to the limit.
    """
    get.side_effect = [problem, _response(b'{"events": [{"id": 1}]}')]
    assert schedule.get_games_for_date(DATE) == ["1"]
    get.side_effect = [problem] * espn.MAX_ATTEMPTS
    assert schedule.get_games_for_date(DATE) is None


def test_summary(get):
    """
    Check that a game's summary is requested with its ID.
    """
    get.return_value = _response(b'{"header": {}}')
    assert espn.get_summary("7") == {"header": {}}
    assert get.call_args.kwargs["params"] == {"event": "7"}


def test_dates():
    """
    Check the times used for today, tomorrow and the next morning.
    """
    today = schedule.get_current_date()
    assert (today.hour, today.minute) == (0, 0)
    assert schedule.get_tomorrow() - today == timedelta(days=1)
    assert schedule.get_morning().hour == 7
    assert schedule.get_current_time() >= today
