"""
Tests for pausing Twitter posts when the account runs out of API credits.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import tweepy

from src.output import twitter_media
from src.output.tweeter import Tweeter


def make_tweeter() -> Tweeter:
    """
    Return a Twitter output with a fake client, without connecting.
    """
    tweeter = object.__new__(Tweeter)
    tweeter.paused_until = None
    tweeter.posts = []
    tweeter.config = MagicMock()
    tweeter.client = MagicMock()
    return tweeter


def payment_required() -> tweepy.HTTPException:
    """
    Return the error that Twitter sends when the account is out of credits.
    """
    response = MagicMock()
    response.status_code = 402
    response.json.return_value = {"title": "Payment Required"}
    return tweepy.HTTPException(response)


def test_available_by_default() -> None:
    """
    Check that Twitter can be used when it is not paused.
    """
    assert make_tweeter().is_available()


def test_upload_credits_depleted_pauses(tmp_path) -> None:
    """
    Check that Twitter is paused when an upload runs out of credits.
    """
    tweeter = make_tweeter()
    clip = tmp_path / "clip.mp4"
    clip.write_bytes(b"0")
    with patch("src.output.tweeter.video.normalize_video"), \
         patch("src.output.tweeter.twitter_media.upload_video",
               side_effect=twitter_media.CreditsDepleted("credits depleted")):
        assert tweeter.upload_video(str(clip)) is None
    assert not tweeter.is_available()


def test_tweet_credits_depleted_pauses() -> None:
    """
    Check that Twitter is paused, without retrying, when a post runs out of credits.
    """
    tweeter = make_tweeter()
    tweeter.client.create_tweet.side_effect = payment_required()
    assert tweeter.post("Touchdown") is None
    assert not tweeter.is_available()
    assert tweeter.client.create_tweet.call_count == 1


def test_pause_expires() -> None:
    """
    Check that Twitter can be used again once the pause is over.
    """
    tweeter = make_tweeter()
    tweeter.paused_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert tweeter.is_available()
