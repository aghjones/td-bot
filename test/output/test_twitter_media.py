"""
Tests for the X v2 chunked video upload. The X API is mocked.
"""

from typing import Any, List
from unittest.mock import MagicMock, patch

import pytest
from requests_oauthlib import OAuth1

from src.output import twitter_media
from src.output.twitter_media import UPLOAD_URL, upload_video

AUTH = OAuth1("ck", "cs", "at", "ats")


def response(status : int, payload : Any = None) -> MagicMock:
    mock = MagicMock()
    mock.status_code = status
    mock.ok = status < 400
    mock.json.return_value = payload or {}
    mock.text = str(payload)
    return mock


@pytest.fixture(name="clip")
def fixture_clip(tmp_path, monkeypatch):
    monkeypatch.setattr(twitter_media, "CHUNK_SIZE", 4)
    path = tmp_path / "clip.mp4"
    path.write_bytes(b"0123456789")  # three chunks of up to 4 bytes
    return str(path)


@pytest.fixture(name="api")
def fixture_api():
    with patch("src.output.twitter_media.requests.post") as post, \
         patch("src.output.twitter_media.requests.get") as get, \
         patch("src.output.twitter_media.time.sleep"):
        yield post, get


def urls(mock : MagicMock) -> List[str]:
    return [call.args[0] for call in mock.call_args_list]


def test_uploads_in_chunks(clip, api) -> None:
    post, get = api
    post.side_effect = [
        response(200, {"data": {"id": "42"}}),
        response(204), response(204), response(204),
        response(200, {"data": {"id": "42"}}),
    ]

    assert upload_video(clip, AUTH) == "42"
    assert urls(post) == [UPLOAD_URL + "/initialize"] + [UPLOAD_URL + "/42/append"] * 3 \
        + [UPLOAD_URL + "/42/finalize"]
    assert post.call_args_list[0].kwargs["json"]["total_bytes"] == 10
    assert [c.kwargs["data"]["segment_index"] for c in post.call_args_list[1:4]] == [0, 1, 2]
    get.assert_not_called()


def test_waits_for_processing(clip, api) -> None:
    post, get = api
    post.side_effect = [
        response(200, {"data": {"id": "42"}}),
        response(204), response(204), response(204),
        response(200, {"data": {"processing_info": {"state": "pending", "check_after_secs": 1}}}),
    ]
    get.side_effect = [
        response(200, {"data": {"processing_info": {"state": "in_progress"}}}),
        response(200, {"data": {"processing_info": {"state": "succeeded"}}}),
    ]

    assert upload_video(clip, AUTH) == "42"
    assert get.call_args.kwargs["params"] == {"command": "STATUS", "media_id": "42"}


def test_processing_failure(clip, api) -> None:
    post, _ = api
    post.side_effect = [
        response(200, {"data": {"id": "42"}}),
        response(204), response(204), response(204),
        response(200, {"data": {"processing_info": {"state": "failed", "error": "bad"}}}),
    ]
    assert upload_video(clip, AUTH) is None


def test_initialize_rejected(clip, api) -> None:
    post, _ = api
    post.return_value = response(403, {"title": "Forbidden"})
    assert upload_video(clip, AUTH) is None
    assert len(post.call_args_list) == 1


def test_append_failure_stops_upload(clip, api) -> None:
    post, _ = api
    post.side_effect = [response(200, {"data": {"id": "42"}}), response(500)]
    assert upload_video(clip, AUTH) is None
    assert len(post.call_args_list) == 2


def test_credits_depleted_raises(clip, api) -> None:
    post, _ = api
    post.side_effect = [
        response(200, {"data": {"id": "42"}}),
        response(204), response(204), response(204),
        response(402, {"title": "Payment Required"}),
    ]
    with pytest.raises(twitter_media.CreditsDepleted):
        upload_video(clip, AUTH)


def test_missing_file(api) -> None:
    assert upload_video("does-not-exist.mp4", AUTH) is None
    api[0].assert_not_called()
