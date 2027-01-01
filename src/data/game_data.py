"""
This module provides classes for storing and querying static game data. This data is
initialized once for a particular game and will never change over the course of play.
"""

from typing import Any, Optional
from datetime import datetime
from dateutil import parser

from src.logger import log
from src.data.team import Team

# ESPN season types
POSTSEASON : int = 3


class GameData:
    """
    The GameData class defines static data about the particular game, such as the teams
    that are playing and when the game starts.
    """

    def __init__(self, summary : Any) -> None:
        """
        Read the teams, date, season and week from an ESPN game summary.
        """
        header      = summary["header"]
        competition = header["competitions"][0]
        competitors = competition["competitors"]

        home = next(c for c in competitors if c["homeAway"] == "home")
        away = next(c for c in competitors if c["homeAway"] == "away")

        self._id          : str      = str(header["id"])
        self._home        : Team     = Team(home)
        self._away        : Team     = Team(away)
        self._date        : datetime = parser.parse(competition["date"])
        self._season      : int      = int(header.get("season", {}).get("year", self._date.year))
        self._season_type : int      = int(header.get("season", {}).get("type", 2))
        self._week        : int      = int(header.get("week", 0))


    def print_constants(self):
        """
        Log the class constants for the current game.
        """
        log.info("Game ID:   " + self.id)
        log.info("Home Team: " + self.home.full_name + " (" + self.home.abbreviation + ")")
        log.info("Away Team: " + self.away.full_name + " (" + self.away.abbreviation + ")")
        log.info("Date/Time: " + self.date.strftime("%I:%M %p %Z"))
        log.info("Hashtags:  " + self.hashtags)


    def get_team(self, team_id : str) -> Optional[Team]:
        """
        Return the team in this game with the given ESPN team ID.
        """
        if team_id == self.home.id:
            return self.home
        if team_id == self.away.id:
            return self.away
        log.error("unknown team: " + str(team_id))
        return None


    def is_home(self, team_id : str) -> bool:
        """
        Return a boolean indicating whether or not the given team ID is the home team.
        """
        return team_id == self.home.id


    @property
    def hashtags(self) -> str:
        """
        Return the hashtags to append to all posts.
        """
        tags = ["#" + self.away.abbreviation + "vs" + self.home.abbreviation]
        for team in (self.away, self.home):
            if team.hashtag:
                tags.append(team.hashtag)
        return " ".join(tags)


    @property
    def id(self) -> str:
        """
        Getter for the ESPN game ID.
        """
        return self._id


    @property
    def home(self) -> Team:
        """
        Getter for the home team field.
        """
        return self._home


    @property
    def away(self) -> Team:
        """
        Getter for the away team field.
        """
        return self._away


    @property
    def date(self) -> datetime:
        """
        Getter for the date field.
        """
        return self._date


    @property
    def season(self) -> int:
        """
        Getter for the season year.
        """
        return self._season


    @property
    def season_type(self) -> int:
        """
        Getter for the ESPN season type (1 = preseason, 2 = regular season, 3 = postseason).
        """
        return self._season_type


    @property
    def week(self) -> int:
        """
        Getter for the week of the season.
        """
        return self._week


    @property
    def is_playoffs(self) -> bool:
        """
        Getter for the is_playoffs field.
        """
        return self._season_type == POSTSEASON


def parse_game_data(summary : Any) -> Optional[GameData]:
    """
    Parse the game data from the given ESPN summary JSON.
    """
    if not summary:
        return None
    try:
        return GameData(summary)
    except (KeyError, IndexError, TypeError, ValueError, StopIteration) as exc:
        log.warning("Invalid game data: " + str(exc))
    return None
