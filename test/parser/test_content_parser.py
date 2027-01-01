"""
Tests for finding touchdowns and enqueueing posts.
"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional
from unittest.mock import patch

import pytest

from src.data.game_data import GameData
from src.data.highlight import MAX_PARTIAL_ATTEMPTS, MAX_POST_ATTEMPTS
from src.data.touchdown import Touchdown
from src.parser.content import ContentParser
from src.video.source import NullVideoSource, VideoSource
from test.fixtures import HOME_ID, scoring_play, summary

PLAY = scoring_play("1", "Luther Burden III 8 Yd pass from Case Keenum (Cairo Santos Kick)",
                    HOME_ID, 7, 0)


class StubVideoSource(VideoSource):
    """
    A video source that returns a canned video once it is available.
    """

    def __init__(self) -> None:
        """
        Create a source without a video that counts how often it is used.
        """
        self.video : Optional[str] = None
        self.calls : int = 0

    def name(self) -> str:
        """
        Return the name of this video source.
        """
        return "stub"

    def find(self, game_data : GameData, touchdown : Touchdown) -> Optional[str]:
        """
        Count the search, and return the video if there is one.
        """
        self.calls += 1
        return self.video


@pytest.fixture(name="enqueued")
def fixture_enqueued():
    """
    Collect the commands that would be added to the queue, with nothing posted yet.
    """
    commands : List = []
    with patch("src.parser.content.command_queue.enqueue", side_effect=commands.append), \
         patch("src.parser.content.output.has_posted_today", return_value={"printer": False}):
        yield commands


def make_parser(source : VideoSource) -> ContentParser:
    """
    Return a parser for the sample game that uses the given video source.
    """
    return ContentParser(GameData(summary([])), source)


def test_waits_for_video_then_posts(enqueued) -> None:
    """
    Check that a touchdown is posted once its clip is available, and only once.
    """
    source = StubVideoSource()
    parser = make_parser(source)

    parser.parse(summary([PLAY]))
    assert not enqueued

    source.video = "https://www.nfl.com/videos/abc"
    parser.parse(summary([PLAY]))
    assert len(enqueued) == 1
    assert enqueued[0].highlight.video == source.video

    # Once queued, the video is not searched for again and the post is not re-enqueued.
    parser.parse(summary([PLAY]))
    assert len(enqueued) == 1
    assert source.calls == 2


def test_null_source_posts_text_only(enqueued) -> None:
    """
    Check that touchdowns are posted without a video when videos are turned off.
    """
    parser = make_parser(NullVideoSource())
    parser.parse(summary([PLAY]))
    assert len(enqueued) == 1
    assert enqueued[0].highlight.video is None


def test_posts_without_video_after_timeout(enqueued) -> None:
    """
    Check that a touchdown is posted without a video once the time limit has passed.
    """
    parser = make_parser(StubVideoSource())
    parser.video_timeout = timedelta(minutes=30)
    parser.parse(summary([PLAY]))
    assert not enqueued

    highlight = parser.highlights["1"]
    highlight.first_seen -= timedelta(minutes=31)
    parser.parse(summary([PLAY]))
    assert len(enqueued) == 1


def test_duplicate_on_all_outputs_is_terminal(enqueued) -> None:
    """
    Check that a touchdown already posted everywhere is not posted again.
    """
    parser = make_parser(NullVideoSource())
    with patch("src.parser.content.output.has_posted_today", return_value={"printer": True}):
        parser.parse(summary([PLAY]))
    assert not enqueued
    assert parser.highlights["1"].post_id == {"_duplicate": None}


def test_retries_after_transient_failure(enqueued) -> None:
    """
    Check that a touchdown is posted again after a failed attempt.
    """
    parser = make_parser(NullVideoSource())
    parser.parse(summary([PLAY]))
    enqueued[0].highlight.post_id = {}  # PostHighlight resets the state after a failure
    parser.parse(summary([PLAY]))
    assert len(enqueued) == 2


def test_waits_before_retrying_a_failed_post(enqueued) -> None:
    """
    Check that a failed post is not tried again until the delay has passed.
    """
    parser = make_parser(NullVideoSource())
    parser.parse(summary([PLAY]))
    highlight = enqueued[0].highlight
    highlight.post_id = {}
    highlight.record_failure()

    parser.parse(summary([PLAY]))
    assert len(enqueued) == 1

    highlight.retry_at -= timedelta(minutes=1)
    parser.parse(summary([PLAY]))
    assert len(enqueued) == 2


def test_retry_delay_doubles_and_stops(enqueued) -> None:
    """
    Check that the delay doubles after each failure, and that the bot stops trying after the limit.
    """
    parser = make_parser(NullVideoSource())
    parser.parse(summary([PLAY]))
    highlight = enqueued[0].highlight
    highlight.post_id = {}

    delays = []
    for _ in range(MAX_POST_ATTEMPTS - 1):
        before = datetime.now(timezone.utc)
        highlight.record_failure()
        delays.append(round((highlight.retry_at - before).total_seconds() / 60))
    assert delays == [1, 2, 4, 8]

    highlight.record_failure()
    highlight.retry_at = None
    parser.parse(summary([PLAY]))
    assert len(enqueued) == 1


def test_corrections_update_unposted_touchdown(enqueued) -> None:
    """
    Check that ESPN's corrections are used when the touchdown has not been posted yet.
    """
    source = StubVideoSource()
    parser = make_parser(source)
    parser.parse(summary([PLAY]))

    corrected = dict(PLAY, text="Kalif Raymond 8 Yd pass from Case Keenum (Cairo Santos Kick)")
    parser.parse(summary([corrected]))
    assert parser.highlights["1"].touchdown.player == "Kalif Raymond"
    assert not enqueued


def test_get_video_timeout(monkeypatch) -> None:
    """
    Check that the time limit is read from the settings, and ignored if it is invalid.
    """
    # pylint: disable=import-outside-toplevel
    from src.parser.content import get_video_timeout
    monkeypatch.delenv("POST_WITHOUT_VIDEO_AFTER_MINUTES", raising=False)
    assert get_video_timeout() is None
    monkeypatch.setenv("POST_WITHOUT_VIDEO_AFTER_MINUTES", "45")
    assert get_video_timeout() == timedelta(minutes=45)
    monkeypatch.setenv("POST_WITHOUT_VIDEO_AFTER_MINUTES", "soon")
    assert get_video_timeout() is None


def test_partial_failure_is_retried_only_where_it_failed(enqueued) -> None:
    """
    Check that only the output that failed is tried again.
    """
    source = StubVideoSource()
    source.video = "https://www.nfl.com/videos/abc"
    parser = make_parser(source)
    parser.parse(summary([PLAY]))
    highlight = enqueued[0].highlight

    with patch("src.command.post_highlight.output") as output:
        output.has_posted_today.return_value = {"bluesky": False, "twitter": False}
        output.post_with_media.return_value = {"bluesky": None, "twitter": {"id": "1"}}
        enqueued[0].execute()

        # Nothing is sent again until the delay has passed.
        parser.parse(summary([PLAY]))
        assert len(enqueued) == 1

        highlight.retry_at = datetime.now(timezone.utc)
        parser.parse(summary([PLAY]))
        assert len(enqueued) == 2
        output.post_with_media.return_value = {"bluesky": {"uri": "u"}, "twitter": None}
        enqueued[1].execute()
        assert output.post_with_media.call_args.args[2] == {"bluesky": False, "twitter": True}

    assert highlight.post_id == {"bluesky": {"uri": "u"}, "twitter": {"id": "1"}}
    parser.parse(summary([PLAY]))
    assert len(enqueued) == 2


def test_partial_failures_are_given_up_eventually(enqueued) -> None:
    """
    Check that the bot stops trying after the limit when one output keeps failing.
    """
    source = StubVideoSource()
    source.video = "https://www.nfl.com/videos/abc"
    parser = make_parser(source)
    executed = 0
    with patch("src.command.post_highlight.output") as output:
        output.has_posted_today.return_value = {"bluesky": False, "twitter": False}
        output.post_with_media.return_value = {"bluesky": None, "twitter": {"id": "1"}}
        for _ in range(MAX_PARTIAL_ATTEMPTS + 2):
            parser.parse(summary([PLAY]))
            if len(enqueued) > executed:
                enqueued[-1].execute()
                executed += 1
            enqueued[-1].highlight.retry_at = None
    assert len(enqueued) == MAX_PARTIAL_ATTEMPTS
