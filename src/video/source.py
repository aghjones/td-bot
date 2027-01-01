"""
This module defines the interface for finding highlight videos of touchdowns.
"""

from abc import ABC, abstractmethod
from typing import Optional

from src.data.game_data import GameData
from src.data.touchdown import Touchdown


class VideoSource(ABC):
    """
    A source of touchdown highlight videos.
    """

    @abstractmethod
    def name(self) -> str:
        """
        Return the name of this video source.
        """

    @abstractmethod
    def find(self, game_data : GameData, touchdown : Touchdown) -> Optional[str]:
        """
        Return a URL (or local file path) for the highlight video of the given touchdown, or
        None if no video is available yet. A returned video is claimed by this touchdown and
        will not be returned for any other touchdown.
        """


class NullVideoSource(VideoSource):
    """
    A video source that never finds videos. Touchdowns are posted as text only.
    """

    def name(self) -> str:
        """
        Return the name of this video source.
        """
        return "none"

    def find(self, game_data : GameData, touchdown : Touchdown) -> Optional[str]:
        """
        Return None, since this source never has a video.
        """
        return None
