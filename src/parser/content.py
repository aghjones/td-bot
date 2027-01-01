"""
This module handles parsing of touchdowns from the game summary data.
"""

import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from src.command.command_queue import command_queue
from src.command.post_highlight import PostHighlight
from src.data.game_data import GameData
from src.data.highlight import Highlight
from src.data.touchdown import parse_touchdowns
from src.logger import log
from src.output import output
from src.video.source import NullVideoSource, VideoSource


def get_video_timeout() -> Optional[timedelta]:
    """
    Return how long to wait for a highlight video before posting the touchdown without one.
    Configured with POST_WITHOUT_VIDEO_AFTER_MINUTES; unset means wait indefinitely.
    """
    value = os.getenv("POST_WITHOUT_VIDEO_AFTER_MINUTES", "").strip()
    if value == "":
        return None
    try:
        return timedelta(minutes=float(value))
    except ValueError:
        log.warning("Invalid POST_WITHOUT_VIDEO_AFTER_MINUTES value " + repr(value))
        return None


# pylint: disable=too-few-public-methods
class ContentParser:
    """
    This class finds the touchdowns in a game and enqueues posts for them.
    """

    def __init__(self, game_data : GameData, video_source : VideoSource):
        """
        Create a parser that finds and posts the touchdowns of one game.
        """
        self.game_data     : GameData             = game_data
        self.video_source  : VideoSource          = video_source
        self.highlights    : Dict[str, Highlight] = {}
        self.video_timeout : Optional[timedelta]  = get_video_timeout()


    def parse(self, summary : Any) -> None:
        """
        Parse the given game summary to determine if there are any new touchdowns to post.
        """
        if not summary:
            return

        for touchdown in parse_touchdowns(summary):
            highlight = self.highlights.get(touchdown.id)

            if highlight is None:
                log.info("Adding touchdown to list: " + str(touchdown))
                highlight = Highlight(self.game_data, touchdown)
                self.highlights[touchdown.id] = highlight

            elif highlight.touchdown != touchdown and not self._is_post_started(highlight):
                # ESPN corrects play details (e.g. the scorer) shortly after the play.
                log.info("Updating touchdown details: " + str(touchdown))
                highlight.touchdown = touchdown

            self._process(highlight)


    def _process(self, highlight : Highlight) -> None:
        """
        Find the video for the highlight and enqueue a post once it is ready.
        """
        if self._is_post_started(highlight):
            return

        if highlight.has_given_up() or not highlight.is_retry_due():
            return

        if highlight.video is None:
            highlight.video = self.video_source.find(self.game_data, highlight.touchdown)

        if highlight.video is None and not self._is_video_wait_over(highlight):
            return

        text : Optional[str] = highlight.get_post()
        if text is None:
            return

        if self._is_duplicate_on_all_outputs(text):
            highlight.post_id = {"_duplicate": None}
            return

        if highlight.post_id:
            log.info("Retrying highlight post: " + str(highlight))
        # Keep the IDs of posts that were sent, so that a retry only goes to the other outputs
        sent = {name: post_id for name, post_id in highlight.post_id.items() if post_id is not None}
        highlight.post_id = {**sent, "_queued": None}
        command_queue.enqueue(PostHighlight(highlight))


    def _is_video_wait_over(self, highlight : Highlight) -> bool:
        """
        Return a boolean indicating whether we should stop waiting for a video and post the
        touchdown as text only.
        """
        if isinstance(self.video_source, NullVideoSource):
            return True
        if self.video_timeout is None:
            return False
        return datetime.now(timezone.utc) - highlight.first_seen >= self.video_timeout


    @staticmethod
    def _is_post_started(highlight : Highlight) -> bool:
        """
        Return True when the highlight is queued, being posted, or should not be retried.
        Successful posts and duplicate posts are terminal.
        """
        if highlight.is_pending or "_queued" in highlight.post_id:
            return True

        if "_retry" in highlight.post_id:
            return False

        if "_duplicate" in highlight.post_id:
            return True

        if (
            len(highlight.post_id) > 0
            and all(not key.startswith("_") for key in highlight.post_id.keys())
            and all(post_id is None for post_id in highlight.post_id.values())
        ):
            return True

        for post_id in highlight.post_id.values():
            if post_id is not None:
                return True
        return False


    @staticmethod
    def _is_duplicate_on_all_outputs(text: str) -> bool:
        """
        Return True when all configured outputs already posted this text today.
        """
        duplicate_status = output.has_posted_today(text)
        return len(duplicate_status) > 0 and all(duplicate_status.values())
