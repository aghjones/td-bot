"""
This module defines the Post Highlight command.
"""

from typing import Dict, Optional

from src.command.command import Command, Priority
from src.data.highlight import Highlight
from src.logger import log
from src.output import output

# pylint: disable=too-few-public-methods
class PostHighlight(Command):
    """
    This class defines the Post Highlight command.
    """

    def __init__(self, highlight : Highlight):
        """
        Create a command that posts the given highlight.
        """
        self.highlight : Highlight = highlight
        super().__init__("Post Highlight", Priority.NORMAL)


    def execute(self) -> None:
        """
        Execute the command.
        """
        self.highlight.is_pending = True

        try:
            text    : Optional[str] = self.highlight.get_post()
            footer  : Optional[str] = self.highlight.get_footer()

            if text is None:
                log.error("Could not post highlight - no post text.")
                self.highlight.post_id = {}
                return

            if footer is None:
                log.error("Could not post highlight - no footer text")
                self.highlight.post_id = {}
                return

            posted = {name: post_id for name, post_id in self.highlight.post_id.items()
                      if post_id is not None}
            skip = {name: duplicate or name in posted
                    for name, duplicate in output.has_posted_today(text).items()}

            if self.highlight.video is None:
                result = output.post(text, skip)
            else:
                result = output.post_with_media(text, self.highlight.video, skip)
            self._save_result({**result, **posted}, skip)
        finally:
            self.highlight.is_pending = False


    def _save_result(self, post_ids : Dict[str, Optional[Dict[str, str]]],
                     skipped : Dict[str, bool]) -> None:
        """
        Store the result of a post, and decide whether or not it should be retried.
        """
        failed = [name for name, post_id in post_ids.items()
                  if post_id is None and not skipped.get(name, False)]

        if len(failed) == len(post_ids):
            # Transient failure (for example, media temporarily unavailable). Allow a later retry.
            self.highlight.post_id = {}
            self.highlight.record_failure()
            return

        if failed:
            # Only some outputs have this touchdown, so retry the others.
            if self.highlight.record_partial_failure():
                self.highlight.post_id = {**post_ids, "_retry": None}
                return
            log.error("Giving up on posting highlight to: " + ", ".join(failed))

        if all(post_id is None for post_id in post_ids.values()):
            # Terminal duplicate for this day; keep sentinel to avoid retries.
            post_ids["_duplicate"] = None
        self.highlight.post_id = post_ids
