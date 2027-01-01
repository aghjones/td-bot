"""
Tests for choosing the video source.
"""

from src.video.factory import create_video_source
from src.video.nfl import NflVideoSource
from src.video.source import NullVideoSource


def test_defaults_to_nfl() -> None:
    """
    Check that NFL.com is used when no source is set.
    """
    assert isinstance(create_video_source(), NflVideoSource)


def test_none_posts_text_only(monkeypatch) -> None:
    """
    Check that videos can be turned off.
    """
    monkeypatch.setenv("VIDEO_SOURCE", "none")
    assert isinstance(create_video_source(), NullVideoSource)


def test_unknown_source_uses_nfl(monkeypatch) -> None:
    """
    Check that NFL.com is used when the source is unknown.
    """
    monkeypatch.setenv("VIDEO_SOURCE", "youtube")
    assert isinstance(create_video_source(), NflVideoSource)
