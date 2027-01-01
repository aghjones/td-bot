"""
Unit tests for media duplicate handling in output coordinator.
"""

import unittest
from unittest.mock import patch

from src.output import output as output_module


class _FakeOutputter:
    """
    A stand-in for an output that counts how often it is used.
    """

    def __init__(self, name: str) -> None:
        """
        Create an available output with no duplicates.
        """
        self._name = name
        self.post_with_media_calls = 0
        self.reply_with_media_calls = 0
        self.has_posted_calls = 0
        self.duplicate = False
        self.available = True

    def name(self) -> str:
        """
        Return the name of this output.
        """
        return self._name

    def is_available(self) -> bool:
        """
        Return whether the output can be used.
        """
        return self.available

    def has_posted(self, _text: str) -> bool:
        """
        Count the check, and return whether the post is a duplicate.
        """
        self.has_posted_calls += 1
        return self.duplicate

    def post_with_media(self, _text: str, _media: str):
        """
        Count the post, and return its ID.
        """
        self.post_with_media_calls += 1
        return {"id": self._name + "-id"}

    def reply_with_media(self, _parent, _text: str, _media: str):
        """
        Count the reply, and return its ID.
        """
        self.reply_with_media_calls += 1
        return {"id": self._name + "-id"}

    def clear_posts(self) -> None:
        """
        Do nothing, since no posts are kept.
        """
        return None

    def set_duplicate_reference_date(self, _value) -> None:
        """
        Do nothing, since the date is not used.
        """
        return None


class TestOutputMediaDuplicates(unittest.TestCase):
    """
    Tests for skipping outputs that already have a post.
    """

    def setUp(self) -> None:
        """
        Use fake outputs for Bluesky and Twitter.
        """
        self.twitter_outputter = _FakeOutputter("twitter")
        self.bluesky_outputter = _FakeOutputter("bluesky")
        patcher = patch.object(output_module.output, "_outputters",
                               [self.bluesky_outputter, self.twitter_outputter])
        patcher.start()
        self.addCleanup(patcher.stop)

    @patch("src.output.output._download_media_once", return_value="local.mp4")
    @patch("src.output.output._is_remote_media", return_value=False)
    def test_twitter_duplicate_skips_only_twitter(self, _remote_mock, download_mock):
        """
        Check that a duplicate on Twitter is still posted to Bluesky.
        """
        self.twitter_outputter.duplicate = True
        media = "https://players.brightcove.net/x/y/index.html?videoId=6394299474112"

        result = output_module.post_with_media("Minnesota goal", media)

        self.assertIsNone(result.get("twitter"))
        self.assertIsNotNone(result.get("bluesky"))
        self.assertEqual(self.twitter_outputter.post_with_media_calls, 0)
        self.assertEqual(self.bluesky_outputter.post_with_media_calls, 1)
        download_mock.assert_called_once()

    @patch("src.output.output._download_media_once", return_value="local.mp4")
    @patch("src.output.output._is_remote_media", return_value=False)
    def test_non_twitter_duplicate_skips_only_that_output(self, _remote_mock, download_mock):
        """
        Check that a duplicate on Bluesky is still posted to Twitter.
        """
        self.bluesky_outputter.duplicate = True
        media = "https://players.brightcove.net/x/y/index.html?videoId=6394299474112"

        result = output_module.post_with_media("Minnesota goal", media)

        self.assertIsNotNone(result.get("twitter"))
        self.assertIsNone(result.get("bluesky"))
        self.assertEqual(self.twitter_outputter.post_with_media_calls, 1)
        self.assertEqual(self.bluesky_outputter.post_with_media_calls, 0)
        download_mock.assert_called_once()

    @patch("src.output.output._download_media_once", return_value=None)
    @patch("src.output.output._is_remote_media", return_value=False)
    def test_post_with_media_missing_local_file_skips_all_outputs(
            self, _remote_mock, download_mock):
        """
        Check that nothing is posted when the video file does not exist.
        """
        media = "missing.mp4"

        result = output_module.post_with_media("Minnesota goal", media)

        self.assertIsNone(result.get("twitter"))
        self.assertIsNone(result.get("bluesky"))
        self.assertEqual(self.twitter_outputter.post_with_media_calls, 0)
        self.assertEqual(self.bluesky_outputter.post_with_media_calls, 0)
        download_mock.assert_called_once()

    @patch("src.output.output._download_media_once", return_value="local.mp4")
    @patch("src.output.output._is_remote_media", return_value=False)
    def test_reply_with_media_duplicate_skips_only_one_output(self, _remote_mock, download_mock):
        """
        Check that a duplicate reply on Twitter is still sent to Bluesky.
        """
        self.twitter_outputter.duplicate = True
        parents = {"twitter": {"id": "t1"}, "bluesky": {"uri": "u1", "cid": "c1"}}

        result = output_module.reply_with_media(
            parents,
            "Goal update\n\nColorado: 4 Minnesota: 3",
            "https://players.brightcove.net/x/y/index.html?videoId=6394299474112",
        )

        self.assertIsNone(result.get("twitter"))
        self.assertIsNotNone(result.get("bluesky"))
        self.assertEqual(self.twitter_outputter.reply_with_media_calls, 0)
        self.assertEqual(self.bluesky_outputter.reply_with_media_calls, 1)
        download_mock.assert_called_once()

    @patch("src.output.output._download_media_once", return_value=None)
    @patch("src.output.output._is_remote_media", return_value=False)
    def test_reply_with_media_missing_local_file_skips_all_outputs(
            self, _remote_mock, download_mock):
        """
        Check that no reply is sent when the video file does not exist.
        """
        parents = {"twitter": {"id": "t1"}, "bluesky": {"uri": "u1", "cid": "c1"}}

        result = output_module.reply_with_media(
            parents,
            "Goal update\n\nColorado: 4 Minnesota: 3",
            "missing.mp4",
        )

        self.assertIsNone(result.get("twitter"))
        self.assertIsNone(result.get("bluesky"))
        self.assertEqual(self.twitter_outputter.reply_with_media_calls, 0)
        self.assertEqual(self.bluesky_outputter.reply_with_media_calls, 0)
        download_mock.assert_called_once()

    @patch("src.output.output._download_media_once", return_value="local.mp4")
    def test_post_with_media_uses_precomputed_duplicate_status(self, download_mock):
        """
        Check that a duplicate status that is passed in is used instead of checking again.
        """
        duplicate_status = {"bluesky": False, "twitter": True}

        result = output_module.post_with_media(
            "Minnesota goal",
            "https://players.brightcove.net/x/y/index.html?videoId=6394299474112",
            duplicate_status=duplicate_status,
        )

        self.assertIsNotNone(result.get("bluesky"))
        self.assertIsNone(result.get("twitter"))
        self.assertEqual(self.twitter_outputter.has_posted_calls, 0)
        self.assertEqual(self.bluesky_outputter.has_posted_calls, 0)
        self.assertEqual(self.twitter_outputter.post_with_media_calls, 0)
        self.assertEqual(self.bluesky_outputter.post_with_media_calls, 1)
        download_mock.assert_called_once()

    @patch("src.output.output._download_media_once")
    @patch("src.output.output._is_remote_media", return_value=False)
    def test_reply_with_media_all_duplicates_skips_download(self, _remote_mock, download_mock):
        """
        Check that the clip is not downloaded when every output already has the reply.
        """
        self.twitter_outputter.duplicate = True
        self.bluesky_outputter.duplicate = True
        parents = {"twitter": {"id": "t1"}, "bluesky": {"uri": "u1", "cid": "c1"}}

        result = output_module.reply_with_media(
            parents,
            "Goal update\n\nColorado: 4 Minnesota: 3",
            "https://players.brightcove.net/x/y/index.html?videoId=6394299474112",
        )

        self.assertIsNone(result.get("twitter"))
        self.assertIsNone(result.get("bluesky"))
        self.assertEqual(self.twitter_outputter.reply_with_media_calls, 0)
        self.assertEqual(self.bluesky_outputter.reply_with_media_calls, 0)
        download_mock.assert_not_called()

    @patch("src.output.output._download_media_once", return_value="local.mp4")
    def test_unavailable_output_is_skipped(self, download_mock):
        """
        Check that an unavailable output is skipped and the other one is still used.
        """
        self.twitter_outputter.available = False

        result = output_module.post_with_media("Minnesota goal", "https://example.test/video")

        self.assertIsNone(result.get("twitter"))
        self.assertIsNotNone(result.get("bluesky"))
        self.assertEqual(self.twitter_outputter.post_with_media_calls, 0)
        download_mock.assert_called_once()

    @patch("src.output.output._download_media_once")
    def test_no_available_outputs_skips_download(self, download_mock):
        """
        Check that the clip is not downloaded when no output is available.
        """
        self.twitter_outputter.available = False
        self.bluesky_outputter.available = False

        result = output_module.post_with_media("Minnesota goal", "https://example.test/video")

        self.assertEqual(result, {"bluesky": None, "twitter": None})
        download_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
