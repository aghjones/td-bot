"""
This module defines the GameThread class.
"""

import os
import traceback
from datetime import datetime, timedelta, timezone
from threading import Thread
from typing import Any, Optional
import pause

from src.data.game_data import GameData, parse_game_data
from src.data.game_state import GameState, parse_game_state
from src.parser import espn
from src.parser.content import ContentParser
from src.video.source import VideoSource
from src.logger import log

POLL_SECONDS : float = 15

# Highlight clips are often uploaded well after the play, so keep looking for videos for a while
# after the game has ended.
POST_GAME_PARSE_MINUTES : float = float(os.getenv("POST_GAME_PARSE_MINUTES", "180"))


# pylint: disable=too-many-instance-attributes
class GameThread(Thread):
    """
    This class extends the Thread class to provide a custom thread used to track a game that is
    currently in progress.
    """

    def __init__(self, game_id : str, video_source : VideoSource) -> None:
        """
        Load the game's data and prepare a thread to follow it.
        """
        self.game_id      : str                     = game_id
        self.game_data    : Optional[GameData]      = parse_game_data(espn.get_summary(game_id))
        self.video_source : VideoSource             = video_source
        self.parser       : Optional[ContentParser] = None
        self.start_time   : datetime                = datetime.now(timezone.utc)
        self.last_data_at : Optional[datetime]      = None
        self.is_complete  : bool                    = False # Followed until the end of the game
        self.done         : bool                    = False # Stopped, whether or not it completed
        if self.game_data is not None:
            self.parser = ContentParser(self.game_data, video_source)
        Thread.__init__(self, daemon=True)


    def __str__(self) -> str:
        """
        Return the game's ID, for the log.
        """
        return "GameThread(" + self.game_id + ")"


    def is_game_over(self) -> bool:
        """
        Return a boolean indicating whether or not this thread has finished processing the game,
        including the post-game window.
        """
        return self.done


    def has_started(self) -> bool:
        """
        Return a boolean indicating whether or not the game's scheduled start time has passed.
        """
        return self.game_data is None or datetime.now(timezone.utc) >= self.game_data.date


    def _parse(self) -> GameState:
        """
        Fetch the game summary, process any touchdowns and return the current game state. A failure
        must not end the thread, since that would stop us from posting the game's other touchdowns.
        """
        summary : Optional[Any] = espn.get_summary(self.game_id)
        if summary is None:
            return GameState.LIVE
        self.last_data_at = datetime.now(timezone.utc)
        if self.parser is not None:
            try:
                self.parser.parse(summary)
            except Exception: # pylint: disable=broad-exception-caught
                log.error("Game " + self.game_id + ": Exception while parsing touchdowns:\n"
                          + traceback.format_exc())
        return parse_game_state(summary)


    def run(self) -> None:
        """
        Continuously parse the touchdowns for this game while it is in progress.
        """
        try:
            self._run()
        finally:
            self.done = True


    def _run(self) -> None:
        """
        Follow the game from kickoff until it ends, then keep looking for late clips for a while.
        """
        if self.game_data is None:
            log.error("Could not retrieve game data for game: " + self.game_id)
            return

        self.game_data.print_constants()
        log.info("Game " + self.game_id + ": Pausing until " + str(self.game_data.date))
        pause.until(self.game_data.date)
        log.info("Game " + self.game_id + ": The game is live.")

        while self._parse() != GameState.FINAL:
            pause.seconds(POLL_SECONDS)
        log.info("Game " + self.game_id + ": The game is over.")

        end_time : datetime = (datetime.now(timezone.utc)
                               + timedelta(minutes=POST_GAME_PARSE_MINUTES))
        log.info("Game " + self.game_id + ": Continuing to parse until " + str(end_time))

        while datetime.now(timezone.utc) < end_time:
            pause.seconds(POLL_SECONDS)
            self._parse()
        self.is_complete = True
        log.info("Game " + self.game_id + ": Parsing complete.")
