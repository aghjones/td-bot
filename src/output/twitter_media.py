"""
This module uploads videos to X with the v2 chunked media upload API. The v1.1 upload endpoint
used by tweepy.API.media_upload is rejected (403 Forbidden) for newer API accounts.

The upload is: initialize, append the file in chunks, finalize, then wait for X to finish
processing the video before it can be attached to a post.
"""

import os
import time
from typing import Any, Optional

import requests
from requests_oauthlib import OAuth1

from src.logger import log

UPLOAD_URL           : str   = "https://api.x.com/2/media/upload"
CHUNK_SIZE           : int   = 4 * 1024 * 1024  # bytes
REQUEST_TIMEOUT      : float = 120
MAXIMUM_PROCESS_WAIT : float = 300  # seconds
DEFAULT_CHECK_AFTER  : float = 5    # seconds


class CreditsDepleted(Exception):
    """
    Raised when X rejects a request because the account has run out of API credits (402).
    """


def _error(step : str, response : requests.Response) -> None:
    """
    Log a failed upload step. Raises CreditsDepleted if the account is out of credits.
    """
    log.error("Twitter - media " + step + " failed with status " + str(response.status_code)
              + ": " + response.text[:500])
    if response.status_code == 402:
        raise CreditsDepleted(response.text[:500])


def _processing_info(payload : Any) -> Optional[dict]:
    """
    Return the processing details from Twitter's response, or None if there are none.
    """
    return (payload or {}).get("data", {}).get("processing_info")


def _wait_for_processing(media_id : str, info : Optional[dict], auth : OAuth1) -> bool:
    """
    Wait until X has finished processing the uploaded video. Returns True when it succeeded.
    """
    deadline = time.monotonic() + MAXIMUM_PROCESS_WAIT
    while info is not None:
        state = info.get("state")
        if state == "succeeded":
            return True
        if state == "failed":
            log.error("Twitter - video processing failed: " + str(info.get("error")))
            return False
        if time.monotonic() >= deadline:
            log.error("Twitter - timed out waiting for video processing.")
            return False

        time.sleep(float(info.get("check_after_secs") or DEFAULT_CHECK_AFTER))
        response = requests.get(UPLOAD_URL, auth=auth, timeout=REQUEST_TIMEOUT,
                                params={"command": "STATUS", "media_id": media_id})
        if not response.ok:
            _error("status", response)
            return False
        info = _processing_info(response.json())
    return True


# pylint: disable=too-many-return-statements
def upload_video(filename : str, auth : OAuth1) -> Optional[str]:
    """
    Upload the given video file and return its media ID, or None if the upload failed.
    Raises CreditsDepleted when the account has no API credits left.
    """
    try:
        total_bytes = os.path.getsize(filename)
        response = requests.post(UPLOAD_URL + "/initialize", auth=auth, timeout=REQUEST_TIMEOUT,
                                 json={"media_type": "video/mp4", "total_bytes": total_bytes,
                                       "media_category": "tweet_video"})
        if not response.ok:
            _error("initialize", response)
            return None
        media_id : str = response.json()["data"]["id"]

        with open(filename, "rb") as file:
            segment = 0
            while chunk := file.read(CHUNK_SIZE):
                response = requests.post(UPLOAD_URL + "/" + media_id + "/append", auth=auth,
                                         timeout=REQUEST_TIMEOUT,
                                         data={"segment_index": segment},
                                         files={"media": ("chunk", chunk,
                                                          "application/octet-stream")})
                if not response.ok:
                    _error("append", response)
                    return None
                segment += 1

        response = requests.post(UPLOAD_URL + "/" + media_id + "/finalize", auth=auth,
                                 timeout=REQUEST_TIMEOUT)
        if not response.ok:
            _error("finalize", response)
            return None

        if not _wait_for_processing(media_id, _processing_info(response.json()), auth):
            return None

    except (requests.exceptions.RequestException, OSError) as err:
        log.error("Twitter - video upload failed: " + str(err))
        return None
    except (ValueError, KeyError, TypeError) as err:
        log.error("Twitter - unexpected media upload response: " + str(err))
        return None

    return media_id
