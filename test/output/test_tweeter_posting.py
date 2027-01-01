"""
Tests for posting to Twitter.
"""

from types import SimpleNamespace
from unittest.mock import patch

import pytest
import requests
import tweepy

from src.output.tweeter import TWITTER_POST_ATTEMPTS, Tweeter

TOUCHDOWN = "Chicago touchdown!\n\nPHI: 0 | CHI: 7\n\n#PHIvsCHI"
PARENT = {"id": "9"}


@pytest.fixture(name="client")
def _client():
    """
    Replace Twitter's client, the upload and the video functions with fakes.
    """
    with patch("src.output.tweeter.tweepy.Client") as client, \
         patch("src.output.tweeter.twitter_media.upload_video", return_value="77") as upload, \
         patch("src.output.tweeter.time.sleep"), \
         patch("src.output.tweeter.video") as video:
        video.download.return_value = True
        client = client.return_value
        client.get_me.return_value = SimpleNamespace(data={"id": 5})
        client.get_users_tweets.return_value = None
        client.create_tweet.return_value = SimpleNamespace(data={"id": "1"})
        client.upload = upload
        client.video = video
        yield client


@pytest.mark.parametrize("error", [
    requests.exceptions.ConnectionError("down"), requests.exceptions.ReadTimeout("slow"),
    tweepy.TweepyException("denied")])
def test_startup_survives_twitter_being_unavailable(client, error):
    """
    Check that the bot still starts when Twitter cannot be reached.
    """
    client.get_me.side_effect = error
    client.get_users_tweets.side_effect = error
    tweeter = Tweeter()
    assert len(tweeter.posts) == 0
    assert tweeter.name() == "twitter"


def test_history_is_loaded_from_every_page(client):
    """
    Check that every page of the post history is loaded.
    """
    client.get_users_tweets.side_effect = [
        SimpleNamespace(data=[SimpleNamespace(text="one")], meta={"next_token": "n"}),
        SimpleNamespace(data=[SimpleNamespace(text="two")], meta={})]
    assert Tweeter().posts == ["one", "two"]


def test_post_and_reply(client):
    """
    Check that posts and replies are sent and remembered.
    """
    tweeter = Tweeter()
    assert tweeter.post("Hello") == {"id": "1"}
    assert tweeter.reply(PARENT, "Update") == {"id": "1"}
    assert client.create_tweet.call_args.kwargs["in_reply_to_tweet_id"] == "9"
    assert tweeter.has_posted("Hello") and tweeter.has_posted("Update")


def test_post_and_reply_with_media(client):
    """
    Check that posts and replies include the uploaded video.
    """
    tweeter = Tweeter()
    assert tweeter.post_with_media(TOUCHDOWN, "https://video") == {"id": "1"}
    assert tweeter.reply_with_media(PARENT, "Update", "https://video") == {"id": "1"}
    assert client.create_tweet.call_args.kwargs["media_ids"] == ["77"]


def test_duplicates_long_text_and_missing_parents_are_not_sent(client):
    """
    Check that duplicates, text that is too long and replies without a parent are not sent.
    """
    tweeter = Tweeter()
    tweeter.add_post(TOUCHDOWN)
    for text in (TOUCHDOWN, "x" * 241):
        assert tweeter.post(text) is None
        assert tweeter.reply(PARENT, text) is None
        assert tweeter.post_with_media(text, "v") is None
        assert tweeter.reply_with_media(PARENT, text, "v") is None
    for parent in (None, {}):
        assert tweeter.reply(parent, "Update") is None
        assert tweeter.reply_with_media(parent, "Update", "v") is None
    client.create_tweet.assert_not_called()


def test_network_errors_are_retried(client):
    """
    Check that a post is tried again after a network error, up to the limit.
    """
    client.create_tweet.side_effect = [requests.exceptions.Timeout("slow"),
                                       SimpleNamespace(data={"id": "2"})]
    assert Tweeter().post("Hello") == {"id": "2"}
    client.create_tweet.side_effect = requests.exceptions.Timeout("slow")
    client.create_tweet.reset_mock()
    assert Tweeter().post("Again") is None
    assert client.create_tweet.call_count == TWITTER_POST_ATTEMPTS


def test_rejected_tweet_is_not_recorded(client):
    """
    Check that a post that Twitter rejects is not remembered as posted.
    """
    client.create_tweet.side_effect = tweepy.TweepyException("429")
    tweeter = Tweeter()
    assert tweeter.post("Hello") is None
    assert not tweeter.has_posted("Hello")


def test_failed_media_is_not_tweeted(client):
    """
    Check that nothing is posted when the download or upload fails.
    """
    tweeter = Tweeter()
    client.upload.return_value = None
    assert tweeter.post_with_media(TOUCHDOWN, "https://video") is None
    assert tweeter.reply_with_media(PARENT, TOUCHDOWN, "https://video") is None
    client.video.download.return_value = False
    assert tweeter.post_with_media(TOUCHDOWN, "https://video") is None
    assert tweeter.reply_with_media(PARENT, TOUCHDOWN, "https://video") is None
    client.create_tweet.assert_not_called()
