"""
Tests for the bot update loop.
"""

from datetime import datetime, timedelta

import pytest

from src import bot
from src.thread_list import ThreadList


class _DummyGameThread: # pylint: disable=too-few-public-methods
    """
    Minimal game thread stub for the update loop test.
    """

    def __init__(self, _game_id: str, _video_source):
        """
        Create a game thread that has not started.
        """
        self.started = False

    def start(self) -> None:
        """
        Record that the thread was started.
        """
        self.started = True


class _StatusThreadAssertsClearBeforeJoin:
    """
    Fake status thread that verifies join happens after thread list clear.
    """

    def __init__(self, target):
        """
        Keep the function, which is never run.
        """
        self.target = target

    def start(self) -> None:
        """
        Do nothing, since this test is only about the order of the steps.
        """
        # Intentionally do not run the target loop; this is an ordering test.
        return

    def join(self) -> None:
        """
        Check that the game threads were cleared first.
        """
        assert bot.threads.is_empty(), "threads must be cleared before status join"


def test_check_for_updates_clears_threads_before_join(monkeypatch) -> None:
    """
    The daily loop should clear shared game threads before joining the status thread,
    otherwise it can deadlock and never reach the next-day pause.
    """

    monkeypatch.setattr(bot, "threads", ThreadList())
    monkeypatch.setattr(bot, "GameThread", _DummyGameThread)
    monkeypatch.setattr(bot, "Thread", _StatusThreadAssertsClearBeforeJoin)
    monkeypatch.setattr(bot.schedule, "get_todays_games", lambda: ["12345"])
    monkeypatch.setattr(bot.command_queue, "start", lambda: None)
    monkeypatch.setattr(bot.output, "clear_posts", lambda: None)

    def _stop_after_first_cycle() -> None:
        """
        End the bot's endless loop after one day.
        """
        raise RuntimeError("stop-loop")

    monkeypatch.setattr(bot, "wait_until_morning", _stop_after_first_cycle)

    with pytest.raises(RuntimeError, match="stop-loop"):
        bot.check_for_updates()


def test_wait_until_morning_sleeps_until_next_day_when_at_boundary(monkeypatch) -> None:
    """
    At exactly the morning boundary, the bot should pause until tomorrow.
    """
    boundary = datetime(2026, 5, 15, 7, 0, 0)
    paused_until = {"value": None}

    monkeypatch.setattr(bot.schedule, "get_current_time", lambda: boundary)
    monkeypatch.setattr(bot.schedule, "get_morning", lambda: boundary)
    monkeypatch.setattr(bot.schedule, "time_to_string", lambda _value: "mock-time")
    monkeypatch.setattr(bot.pause, "until", lambda value: paused_until.__setitem__("value", value))

    bot.wait_until_morning()

    assert paused_until["value"] == boundary + timedelta(days=1)


@pytest.mark.parametrize("value,expected", [(None, []), ("0", []), ("120", [120.0]), ("x", [])])
def test_run_waits_for_the_previous_copy(monkeypatch, value, expected) -> None:
    """
    The delay should come before the first schedule check, and be off by default.
    """
    calls : list = []
    if value is None:
        monkeypatch.delenv("START_DELAY_SECONDS", raising=False)
    else:
        monkeypatch.setenv("START_DELAY_SECONDS", value)
    monkeypatch.setattr(bot.pause, "seconds", calls.append)
    monkeypatch.setattr(bot, "check_for_updates", lambda: calls.append("started"))
    bot.run()
    assert calls == expected + ["started"]
