"""
Unit tests for PostHighlight retry state handling.
"""

import unittest
from unittest.mock import patch
from typing import Dict, Optional

from src.command.post_highlight import PostHighlight
from src.data.highlight import MAX_PARTIAL_ATTEMPTS


class _FakeHighlight:
    """
    A stand-in for a highlight that is ready to post.
    """

    def __init__(self) -> None:
        """
        Create a highlight with a video that has not been posted.
        """
        self.video = "https://example.test/video"
        self.post_id: Dict[str, Optional[Dict[str, str]]] = {}
        self.is_pending = False
        self.failures = 0
        self.partial_attempts = 0

    def record_failure(self):
        """
        Count a failed attempt.
        """
        self.failures += 1

    def record_partial_failure(self):
        """
        Count an attempt where only some outputs failed, and return whether to try again.
        """
        self.partial_attempts += 1
        return self.partial_attempts < MAX_PARTIAL_ATTEMPTS

    def get_post(self):
        """
        Return the text of the post.
        """
        return "Goal text\n\nColorado: 3 Minnesota: 2"

    def get_footer(self):
        """
        Return the score line.
        """
        return "Colorado: 3 Minnesota: 2"


class TestPostHighlight(unittest.TestCase):
    """
    Tests for the command that posts a highlight.
    """

    @patch("src.command.post_highlight.output.post_with_media")
    @patch("src.command.post_highlight.output.has_posted_today")
    def test_transient_failure_resets_post_id_for_retry(
            self, has_posted_today_mock, post_with_media_mock):
        """
        Check that a highlight can be tried again after every output fails.
        """
        has_posted_today_mock.return_value = {"bluesky": False, "twitter": False}
        post_with_media_mock.return_value = {"bluesky": None, "twitter": None}

        highlight = _FakeHighlight()
        command = PostHighlight(highlight)
        command.execute()

        self.assertEqual(highlight.post_id, {})
        self.assertEqual(highlight.failures, 1)

    @patch("src.command.post_highlight.output.post_with_media")
    @patch("src.command.post_highlight.output.has_posted_today")
    def test_all_duplicate_keeps_terminal_state(self, has_posted_today_mock, post_with_media_mock):
        """
        Check that a highlight already posted everywhere is marked as a duplicate.
        """
        has_posted_today_mock.return_value = {"bluesky": True, "twitter": True}
        post_with_media_mock.return_value = {"bluesky": None, "twitter": None}

        highlight = _FakeHighlight()
        command = PostHighlight(highlight)
        command.execute()

        self.assertEqual(
            highlight.post_id,
            {"bluesky": None, "twitter": None, "_duplicate": None},
        )

    @patch("src.command.post_highlight.output.post_with_media")
    @patch("src.command.post_highlight.output.has_posted_today")
    def test_partial_duplicate_failure_stops_after_limited_retries(
            self, has_posted_today_mock, post_with_media_mock):
        """
        Check that retries stop after the limit when one output keeps failing and the other is a
        duplicate.
        """
        has_posted_today_mock.return_value = {"bluesky": False, "twitter": True}
        post_with_media_mock.return_value = {"bluesky": None, "twitter": None}

        highlight = _FakeHighlight()
        for _ in range(MAX_PARTIAL_ATTEMPTS - 1):
            PostHighlight(highlight).execute()
            self.assertIn("_retry", highlight.post_id)
        PostHighlight(highlight).execute()

        self.assertEqual(
            highlight.post_id,
            {"bluesky": None, "twitter": None, "_duplicate": None},
        )

    @patch("src.command.post_highlight.output.post_with_media")
    @patch("src.command.post_highlight.output.has_posted_today")
    def test_partial_failure_retries_only_the_failed_output(
            self, has_posted_today_mock, post_with_media_mock):
        """
        Check that a retry only posts to the output that failed.
        """
        has_posted_today_mock.return_value = {"bluesky": False, "twitter": False}
        post_with_media_mock.return_value = {"bluesky": None, "twitter": {"id": "1"}}

        highlight = _FakeHighlight()
        PostHighlight(highlight).execute()

        self.assertIn("_retry", highlight.post_id)
        self.assertEqual(highlight.post_id["twitter"], {"id": "1"})

        post_with_media_mock.return_value = {"bluesky": {"uri": "u"}, "twitter": None}
        PostHighlight(highlight).execute()

        self.assertEqual(post_with_media_mock.call_args.args[2],
                         {"bluesky": False, "twitter": True})
        self.assertEqual(highlight.post_id, {"bluesky": {"uri": "u"}, "twitter": {"id": "1"}})

    @patch("src.command.post_highlight.output.post_with_media")
    @patch("src.command.post_highlight.output.has_posted_today")
    def test_duplicate_status_is_passed_to_post_with_media(
            self, has_posted_today_mock, post_with_media_mock):
        """
        Check that the duplicate status is reused when posting, instead of being looked up again.
        """
        duplicate_status = {"bluesky": False, "twitter": True}
        has_posted_today_mock.return_value = duplicate_status
        post_with_media_mock.return_value = {"bluesky": None, "twitter": None}

        highlight = _FakeHighlight()
        command = PostHighlight(highlight)
        command.execute()

        post_with_media_mock.assert_called_once_with(
            highlight.get_post(),
            highlight.video,
            duplicate_status,
        )
        self.assertFalse(highlight.is_pending)

    @patch("src.command.post_highlight.output.post")
    @patch("src.command.post_highlight.output.has_posted_today")
    def test_text_only_post(self, has_posted_today_mock, post_mock):
        """
        Check that a highlight without a video is posted as text.
        """
        has_posted_today_mock.return_value = {"twitter": False}
        post_mock.return_value = {"twitter": {"id": "1"}}

        highlight = _FakeHighlight()
        highlight.video = None
        PostHighlight(highlight).execute()

        self.assertEqual(highlight.post_id, {"twitter": {"id": "1"}})

    def test_missing_text_is_not_posted(self):
        """
        Check that nothing is posted when the text or score line is missing.
        """
        for method in ("get_post", "get_footer"):
            highlight = _FakeHighlight()
            with patch.object(highlight, method, return_value=None), \
                 patch("src.command.post_highlight.output.post_with_media") as post_mock:
                PostHighlight(highlight).execute()
            post_mock.assert_not_called()
            self.assertEqual(highlight.post_id, {})


if __name__ == "__main__":
    unittest.main()
