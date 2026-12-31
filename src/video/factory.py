"""
This module creates the configured video source.
"""

import os

from src.logger import log
from src.video.nfl import NflVideoSource
from src.video.source import NullVideoSource, VideoSource


def create_video_source() -> VideoSource:
    """
    Create the video source selected by the VIDEO_SOURCE environment variable: "nfl" (the
    default) or "none" for text-only posts.
    """
    selected = os.getenv("VIDEO_SOURCE", "nfl").strip().lower()

    if selected == "none":
        return NullVideoSource()

    if selected != "nfl":
        log.error("Unknown VIDEO_SOURCE " + repr(selected) + "; using nfl.")
    return NflVideoSource()
