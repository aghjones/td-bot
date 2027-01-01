"""
This module defines the Team class.
"""

from typing import Any

# Official team hashtags (X shows these with the team's logo), keyed by ESPN abbreviation.
hashtags = {
    "ARI": "#RiseUpRedSea",
    "ATL": "#DirtyBirds",
    "BAL": "#RavensFlock",
    "BUF": "#BillsMafia",
    "CAR": "#KeepPounding",
    "CHI": "#DaBears",
    "CIN": "#WhoDey",
    "CLE": "#DawgPound",
    "DAL": "#DallasCowboys",
    "DEN": "#BroncosCountry",
    "DET": "#OnePride",
    "GB":  "#GoPackGo",
    "HOU": "#HTownMade",
    "IND": "#ForTheShoe",
    "JAX": "#DUUUVAL",
    "KC":  "#ChiefsKingdom",
    "LAC": "#BoltUp",
    "LAR": "#RamsHouse",
    "LV":  "#RaiderNation",
    "MIA": "#PhinsUp",
    "MIN": "#Skol",
    "NE":  "#NEPats",
    "NO":  "#Saints",
    "NYG": "#BigBlue",
    "NYJ": "#JetUp",
    "PHI": "#FlyEaglesFly",
    "PIT": "#HereWeGo",
    "SEA": "#Seahawks",
    "SF":  "#FTTB",
    "TB":  "#WeAreTheKrewe",
    "TEN": "#TitanUp",
    "WSH": "#RaiseHail",
}


class Team:
    """
    The team class. This class contains the various names that can be used for a team.
    """

    def __init__(self, data : Any) -> None:
        """
        Read a team's names from ESPN's data and look up its hashtag.
        """
        team = data["team"]
        self._id           : str = str(team["id"])
        self._abbreviation : str = team["abbreviation"]
        self._location     : str = team.get("location", "")
        self._team_name    : str = team.get("name", "")
        self._full_name    : str = team.get("displayName", self._location + " " + self._team_name)
        self._hashtag      : str = hashtags.get(self._abbreviation, "")

    @property
    def id(self) -> str:
        """
        Getter for the ESPN team ID.
        """
        return self._id

    @property
    def location(self) -> str:
        """
        Getter for the team location.
        """
        return self._location

    @property
    def team_name(self) -> str:
        """
        Getter for the team name.
        """
        return self._team_name

    @property
    def abbreviation(self) -> str:
        """
        Getter for the team abbreviation.
        """
        return self._abbreviation

    @property
    def full_name(self) -> str:
        """
        Getter for the team full name.
        """
        return self._full_name

    @property
    def hashtag(self) -> str:
        """
        Getter for the team hashtag.
        """
        return self._hashtag
