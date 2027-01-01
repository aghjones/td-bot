"""
Tests for posting to Bluesky.
"""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
import requests

from src.command.post_highlight import PostHighlight
from src.output import output as output_module
from src.output.bluesky import BlueSky

TOUCHDOWN = "Chicago touchdown!\n\nA B runs it in from 3 yards out.\n\nPHI: 0 | CHI: 7\n\n#PHIvsCHI"
NEXT_TOUCHDOWN = TOUCHDOWN.replace("PHI: 0", "PHI: 7")
SESSION = {"did": "did:plc:x", "accessJwt": "a", "refreshJwt": "r"}
PARENT = {"uri": "parent-uri", "cid": "parent-cid"}


def _response(payload=None, ok=True, error=None):
    """
    Return a fake Bluesky response.
    """
    response = MagicMock(ok=ok, status_code=200 if ok else 500, text="body")
    response.json.return_value = payload
    if error is not None:
        response.json.side_effect = error
    return response


def _feed(*texts, cursor=None, created="2026-12-20T17:00:00Z"):
    """
    Return a fake page of the account's posts.
    """
    feed = {"feed": [{"post": {"uri": "found-uri", "cid": "found-cid",
                               "record": {"text": text, "createdAt": created}}}
                     for text in texts]}
    return {**feed, "cursor": cursor} if cursor else feed


class _Api:
    """
    Stands in for the Bluesky HTTP API.
    """

    def __init__(self):
        """
        Accept sign-ins, uploads and posts by default, with an empty post history.
        """
        self.records = []
        self.create = _response({"uri": "new-uri", "cid": "new-cid"})
        self.session = _response(SESSION)
        self.upload = _response({"blob": {"ref": "blob"}})
        self.feeds = [_response(_feed())]
        self.feed_params = []

    def post(self, url, **kwargs):
        """
        Record a post, and return the response set for this kind of request.
        """
        if url.endswith("createSession"):
            result = self.session
        elif url.endswith("uploadBlob"):
            result = self.upload
        else:
            self.records.append(kwargs["json"]["record"])
            result = self.create
        if isinstance(result, Exception):
            raise result # pylint: disable=raising-non-exception
        return result

    def get(self, _url, **kwargs):
        """
        Return the next page of the post history.
        """
        self.feed_params.append(kwargs["params"])
        result = self.feeds.pop(0) if len(self.feeds) > 1 else self.feeds[0]
        if callable(result) and not isinstance(result, MagicMock):
            result = result()
        if isinstance(result, Exception):
            raise result
        return result


@pytest.fixture(name="api")
def _api():
    """
    Replace Bluesky's API and the video functions with fakes.
    """
    api = _Api()
    with patch("src.output.bluesky.requests.post", api.post), \
         patch("src.output.bluesky.requests.get", api.get), \
         patch("src.output.bluesky.time.sleep"), \
         patch("src.output.bluesky.video") as video:
        video.download.return_value = True
        video.read.return_value = b"data"
        video.get_aspect_ratio.return_value = (1280, 720)
        yield api


@pytest.fixture(name="bluesky")
def _bluesky(api):  # pylint: disable=unused-argument
    """
    Return a Bluesky output that uses the fake API, with a fixed date.
    """
    with patch("src.output.bluesky.schedule.get_current_date",
               return_value=datetime(2026, 12, 20)), \
         patch("src.output.bluesky.atproto.Client"):
        return BlueSky()


def test_first_touchdown_after_restart_is_not_posted_again(api, bluesky):
    """
    Check that a touchdown posted before a restart is not posted again.
    """
    api.feeds = [_response(_feed(TOUCHDOWN))]
    highlight = MagicMock(post_id={}, partial_attempts=0, video="https://video")
    highlight.get_post.return_value = TOUCHDOWN
    with patch.object(output_module.output, "_outputters", [bluesky]):
        PostHighlight(highlight).execute()
    assert api.records == []
    assert "_duplicate" in highlight.post_id


def test_history_is_read_past_the_first_page(api, bluesky):
    """
    Check that older pages of the post history are also checked for duplicates.
    """
    api.feeds = [_response(_feed(NEXT_TOUCHDOWN, cursor="page2")), _response(_feed(TOUCHDOWN))]
    assert bluesky.has_posted_today(TOUCHDOWN)
    assert [params.get("cursor") for params in api.feed_params] == [None, "page2"]


def test_history_stops_at_the_first_page_from_another_day(api, bluesky):
    """
    Check that the post history is not read further back than needed.
    """
    api.feeds = [_response(_feed("old", cursor="more", created="2026-12-01T17:00:00Z"))]
    assert not bluesky.has_posted_today(TOUCHDOWN)
    assert len(api.feed_params) == 1


def test_history_is_retried_when_it_could_not_be_loaded(api, bluesky):
    """
    Check that the post history is loaded again after a failed attempt.
    """
    api.feeds = [requests.exceptions.ConnectionError("down"), _response(_feed(TOUCHDOWN))]
    assert not bluesky.has_posted_today(TOUCHDOWN)
    assert bluesky.has_posted_today(TOUCHDOWN)


def test_nothing_is_posted_until_the_history_is_loaded(api, bluesky):
    """
    Check that nothing is posted while we can't tell what has already been posted.
    """
    api.feeds = [requests.exceptions.ConnectionError("down")]
    assert bluesky.post("Hello") is None
    assert bluesky.reply(PARENT, "Hello") is None
    assert bluesky.post_with_media(TOUCHDOWN, "v") is None
    assert bluesky.reply_with_media(PARENT, TOUCHDOWN, "v") is None
    assert api.records == []

    api.feeds = [_response(_feed())]
    assert bluesky.post_with_media(TOUCHDOWN, "v") is not None


def test_videos_are_not_posted_twice(api, bluesky):
    """
    Check that a video with the same text is not posted again.
    """
    assert bluesky.post_with_media(TOUCHDOWN, "v") is not None
    assert bluesky.post_with_media(TOUCHDOWN, "v") is None
    assert bluesky.reply_with_media(PARENT, TOUCHDOWN, "v") is None
    assert len(api.records) == 1


def test_post_with_media(api, bluesky):
    """
    Check that a post has its video, aspect ratio and hashtags, and is remembered.
    """
    post = bluesky.post_with_media(TOUCHDOWN, "https://video")
    assert post == {"uri": "new-uri", "cid": "new-cid"}
    assert api.records[0]["embed"]["video"] == {"ref": "blob"}
    assert api.records[0]["embed"]["aspectRatio"] == {"width": 1280, "height": 720}
    assert api.records[0]["facets"][0]["features"][0]["tag"] == "PHIvsCHI"
    assert bluesky.has_posted(TOUCHDOWN)


def test_reply_references_the_parent(api, bluesky):
    """
    Check that replies point to the post they answer.
    """
    assert bluesky.reply(PARENT, "Update") is not None
    assert bluesky.reply_with_media(PARENT, "Update with video", "https://video") is not None
    for record in api.records:
        assert record["reply"] == {"root": PARENT, "parent": PARENT}


def test_reply_needs_a_complete_parent(api, bluesky):
    """
    Check that a reply is not sent without the details of the post it answers.
    """
    for parent in (None, {}, {"uri": "u"}):
        assert bluesky.reply(parent, "Update") is None
        assert bluesky.reply_with_media(parent, "Update", "https://video") is None
    assert api.records == []


def test_text_posts_skip_duplicates_and_long_text(api, bluesky):
    """
    Check that duplicates and text that is too long are not posted.
    """
    assert bluesky.post("Hello") is not None
    assert bluesky.post("Hello") is None
    assert bluesky.reply(PARENT, "Hello") is None
    for send in (bluesky.post, lambda text: bluesky.reply(PARENT, text),
                 lambda text: bluesky.post_with_media(text, "v"),
                 lambda text: bluesky.reply_with_media(PARENT, text, "v")):
        assert send("x" * 241) is None
    assert len(api.records) == 1


@pytest.mark.parametrize("session", [
    requests.exceptions.ConnectionError("down"), _response(ok=False),
    _response(error=ValueError("not json")), _response({"did": "x"})])
def test_nothing_is_sent_without_a_session(api, bluesky, session):
    """
    Check that nothing is posted when signing in fails.
    """
    api.session = session
    assert bluesky.post("Hello") is None
    assert bluesky.reply(PARENT, "Hello") is None
    assert bluesky.post_with_media(TOUCHDOWN, "v") is None
    assert bluesky.reply_with_media(PARENT, TOUCHDOWN, "v") is None
    assert api.records == []


@pytest.mark.parametrize("upload", [
    requests.exceptions.ConnectionError("down"), _response(ok=False)])
def test_failed_upload_is_not_posted(api, bluesky, upload):
    """
    Check that nothing is posted when the video upload fails.
    """
    api.upload = upload
    assert bluesky.post_with_media(TOUCHDOWN, "v") is None
    assert bluesky.reply_with_media(PARENT, TOUCHDOWN, "v") is None
    assert api.records == []


@pytest.mark.parametrize("create", [_response(ok=False), _response({"unexpected": 1})])
def test_rejected_post_returns_none(api, bluesky, create):
    """
    Check that a post that Bluesky rejects returns None.
    """
    api.create = create
    assert bluesky.post("Hello") is None


def test_post_created_despite_a_timeout_is_found(api, bluesky):
    """
    Check that a post that was created despite a timeout is found and remembered.
    """
    api.create = requests.exceptions.Timeout("slow")
    api.feeds = [_response(_feed()), lambda: _response(
        _feed("Hello", created=api.records[0]["createdAt"]))]
    assert bluesky.post("Hello") == {"uri": "found-uri", "cid": "found-cid"}
    assert bluesky.has_posted("Hello")


def test_post_lost_to_a_timeout_can_be_retried(api, bluesky):
    """
    Check that a post that was not created because of a timeout can be tried again.
    """
    api.create = requests.exceptions.Timeout("slow")
    api.feeds = [_response(_feed("Hello", created="2026-01-01T00:00:00Z"))]
    assert bluesky.post("Hello") is None
    assert not bluesky.has_posted("Hello")


def test_changing_the_reference_date_reloads_history(api, bluesky):
    """
    Check that changing the date loads the posts for that date.
    """
    bluesky.has_posted_today("x")
    api.feeds = [_response(_feed(TOUCHDOWN))]
    bluesky.set_duplicate_reference_date(datetime(2026, 12, 19))
    assert bluesky.has_posted(TOUCHDOWN)
