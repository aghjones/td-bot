"""
Unit tests for duplicate reference date propagation in Output.
"""

import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from src.output.output import Output


class _FakeConfiguredOutputter:
    """
    A stand-in for an output that records the dates it is given.
    """

    def __init__(self, name: str) -> None:
        """
        Create an output that has not been given a date.
        """
        self._name = name
        self.reference_dates: list = []

    def name(self) -> str:
        """
        Return the name of this output.
        """
        return self._name

    def is_available(self) -> bool:
        """
        Return that the output can always be used.
        """
        return True

    def set_duplicate_reference_date(self, value) -> None:
        """
        Record the date.
        """
        self.reference_dates.append(value)

    def post(self, _text: str):
        """
        Do nothing, since these tests do not post.
        """
        return None

    def reply(self, _parent, _text: str):
        """
        Do nothing, since these tests do not post.
        """
        return None

    def post_with_media(self, _text: str, _media: str):
        """
        Do nothing, since these tests do not post.
        """
        return None

    def reply_with_media(self, _parent, _text: str, _media: str):
        """
        Do nothing, since these tests do not post.
        """
        return None

    def has_posted(self, _text: str) -> bool:
        """
        Return that nothing has been posted.
        """
        return False

    def has_posted_today(self, _query: str = "") -> bool:
        """
        Return that nothing has been posted today.
        """
        return False

    def clear_posts(self) -> None:
        """
        Do nothing, since no posts are kept.
        """
        return None


class TestOutputReferenceDate(unittest.TestCase):
    """
    Tests for changing the date used to find duplicates.
    """

    @patch("src.output.output.Tweeter")
    @patch("src.output.output.BlueSky")
    def test_set_duplicate_reference_date_reconfigures_outputters(self,
                                                                  mock_bluesky,
                                                                  mock_tweeter):
        """
        Check that changing the date creates new outputs that use it.
        """
        bluesky_initial = _FakeConfiguredOutputter("bluesky")
        twitter_initial = _FakeConfiguredOutputter("twitter")
        bluesky_updated = _FakeConfiguredOutputter("bluesky")
        twitter_updated = _FakeConfiguredOutputter("twitter")

        mock_bluesky.side_effect = [bluesky_initial, bluesky_updated]
        mock_tweeter.side_effect = [twitter_initial, twitter_updated]

        output = Output()
        initial_reference_date = output._duplicate_reference_date # pylint: disable=protected-access
        target_date = datetime(2026, 5, 4, tzinfo=timezone.utc)

        output.set_duplicate_reference_date(target_date)

        self.assertEqual(bluesky_initial.reference_dates, [initial_reference_date])
        self.assertEqual(twitter_initial.reference_dates, [initial_reference_date])
        self.assertEqual(bluesky_updated.reference_dates, [target_date])
        self.assertEqual(twitter_updated.reference_dates, [target_date])
        self.assertIs(output.outputters[0], bluesky_updated)
        self.assertIs(output.outputters[1], twitter_updated)


if __name__ == "__main__":
    unittest.main()
