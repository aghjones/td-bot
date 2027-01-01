"""
This module contains parsing of an ESPN scoring play into a touchdown event.
"""

import re
from enum import Enum
from typing import Any, List, Optional

# Player names never contain digits or parentheses, so a name can't swallow the yardage.
PLAYER : str = r"(?P<player>[^\d()]+?)"
# "8 Yd", "35 Yds", "35 yd."
YARDS  : str = r"(?P<yards>-?\d+) Yds?\.?"

# "Luther Burden III 8 Yd pass from Case Keenum (Cairo Santos Kick)"
PASS_PATTERN = re.compile(rf"^{PLAYER} {YARDS} pass from (?P<passer>[^()]+?)$", re.IGNORECASE)
# "Jalen Hurts 1 Yd Rush (Jake Elliott Kick)"
RUSH_PATTERN = re.compile(rf"^{PLAYER} {YARDS} (?:rush|run)$", re.IGNORECASE)
# "Blocked Kick Recovered by Jordan Davis (PHI) Jordan Davis 61 Yd Touchown Return"
BLOCKED_PATTERN = re.compile(
    rf"^Blocked (?:Kick|Punt|Field Goal) Recovered by (?P<player>[^()]+?) \(\w+\) .*?{YARDS} ",
    re.IGNORECASE)
# "Will Anderson Jr. Fumble Recovery in End Zone"
END_ZONE_PATTERN = re.compile(
    rf"^{PLAYER} (?P<play>(?:Blocked (?:Punt|Kick|Field Goal) |Fumble |Punt |Kickoff |Kick )?"
    r"Recovery) in (?:the )?End Zone$", re.IGNORECASE)
# "DeMarcus Lawrence 34 Yd Fumble Recovery by Tyrice Knight For 34 Yd Loss": the first player
# returned the fumble for the touchdown.
FUMBLE_BY_PATTERN = re.compile(rf"^{PLAYER} {YARDS} Fumble Recovery by .+$", re.IGNORECASE)
# "T.J. Watt 35 Yd Interception Return (Chris Boswell Kick)"
OTHER_PATTERN = re.compile(rf"^{PLAYER} {YARDS} (?P<play>[A-Za-z ]+)$", re.IGNORECASE)


class Kind(Enum):
    """
    The kind of touchdown.
    """
    PASSING = 1
    RUSHING = 2
    OTHER    = 3  # returns and recoveries
    END_ZONE = 4  # recoveries in the end zone, which have no yardage
    UNKNOWN  = 5  # the play text could not be parsed


def is_touchdown(play : Any) -> bool:
    """
    Return a boolean indicating whether or not the given scoring play is a touchdown.
    """
    return play.get("scoringType", {}).get("name") == "touchdown"


def strip_extra_point(text : str) -> str:
    """
    Remove the trailing extra point/two point conversion description from the play text.
    """
    return re.sub(r"\s*\([^()]*\)\s*$", "", text).strip()


def play_name(play : str) -> str:
    """
    Return a play description as it should read in a post, e.g. "interception return" or
    "blocked punt return" (ESPN sometimes writes "return of blocked punt").
    """
    name = play.strip().lower()
    return re.sub(r"^return of (blocked .+)$", r"\1 return", name)


def blocked_kick_name(type_text : str) -> str:
    """
    Return the description of a blocked kick return from the ESPN play type.
    """
    lowered = type_text.lower()
    if "punt" in lowered:
        return "blocked punt return"
    if "field goal" in lowered:
        return "blocked field goal return"
    return "blocked kick return"


def ordinal(number : int) -> str:
    """
    Return the ordinal string for the given number (1st, 2nd, 3rd, 4th...).
    """
    if 10 <= number % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return str(number) + suffix


# pylint: disable=too-many-instance-attributes
class Touchdown:
    """
    A touchdown scored in a game.
    """

    def __init__(self, play : Any) -> None:
        """
        Create a touchdown from an ESPN scoring play. The play's score includes the extra point or
        two point conversion once ESPN has recorded it, which is almost always the case by the time
        the highlight video is available.
        """
        self.id          : str           = str(play["id"])
        self.team_id     : str           = str(play["team"]["id"])
        self.text        : str           = play.get("text", "")
        self.type_text   : str           = play.get("type", {}).get("text", "")
        self.quarter     : int           = int(play["period"]["number"])
        self.clock       : str           = play["clock"]["displayValue"]
        self.kind        : Kind          = Kind.UNKNOWN
        self.player      : Optional[str] = None
        self.passer      : Optional[str] = None
        self.yards       : Optional[int] = None
        self.play_name   : Optional[str] = None
        self.home_score  : int           = int(play["homeScore"])
        self.away_score  : int           = int(play["awayScore"])

        self._parse_text()


    def _parse_text(self) -> None:
        """
        Determine who scored, and how, from the play text.
        """
        text = strip_extra_point(self.text)

        match = PASS_PATTERN.match(text)
        if match:
            self.kind   = Kind.PASSING
            self.player = match.group("player")
            self.passer = match.group("passer")
            self.yards  = int(match.group("yards"))
            return

        match = RUSH_PATTERN.match(text)
        if match:
            self.kind   = Kind.RUSHING
            self.player = match.group("player")
            self.yards  = int(match.group("yards"))
            return

        match = BLOCKED_PATTERN.match(text)
        if match:
            self.kind      = Kind.OTHER
            self.player    = match.group("player")
            self.yards     = int(match.group("yards"))
            self.play_name = blocked_kick_name(self.type_text)
            return

        match = END_ZONE_PATTERN.match(text)
        if match:
            self.kind      = Kind.END_ZONE
            self.player    = match.group("player")
            self.play_name = play_name(match.group("play"))
            return

        match = FUMBLE_BY_PATTERN.match(text)
        if match:
            self.kind      = Kind.OTHER
            self.player    = match.group("player")
            self.yards     = int(match.group("yards"))
            self.play_name = "fumble return"
            return

        match = OTHER_PATTERN.match(text)
        if match:
            self.kind      = Kind.OTHER
            self.player    = match.group("player")
            self.yards     = int(match.group("yards"))
            self.play_name = play_name(match.group("play"))
            return


    def __eq__(self, other) -> bool:
        """
        Return whether both are the same touchdown with the same details, so that corrections are
        noticed.
        """
        return (isinstance(other, Touchdown) and
                self.id == other.id and
                self.text == other.text and
                self.clock == other.clock and
                self.quarter == other.quarter and
                self.home_score == other.home_score and
                self.away_score == other.away_score)


    def __str__(self) -> str:
        """
        Return the touchdown's ID and play text, for the log.
        """
        return "Touchdown(" + self.id + ": " + self.text + ")"


    @property
    def players(self) -> List[str]:
        """
        Return the players involved in the touchdown, scorer first.
        """
        return [name for name in (self.player, self.passer) if name is not None]


    @property
    def is_overtime(self) -> bool:
        """
        Return a boolean indicating whether or not the touchdown was scored in overtime.
        """
        return self.quarter > 4


    @property
    def period_string(self) -> str:
        """
        Return the period as a string, e.g. "the 1st quarter", "overtime" or "the 2nd overtime".
        """
        if not self.is_overtime:
            return "the " + ordinal(self.quarter) + " quarter"
        overtime = self.quarter - 4
        if overtime == 1:
            return "overtime"
        return "the " + ordinal(overtime) + " overtime"


    @property
    def time_string(self) -> str:
        """
        Return the time of the touchdown, e.g. "with 8:47 left in the 1st quarter".
        """
        if self.clock in ("0:00", "00:00"):
            return "as time expired in " + self.period_string
        return "with " + self.clock + " left in " + self.period_string


def parse_touchdowns(summary : Any) -> List[Touchdown]:
    """
    Return the touchdowns in the given ESPN summary, in the order they were scored.
    """
    touchdowns : List[Touchdown] = []

    for play in summary.get("scoringPlays", []) or []:
        if not is_touchdown(play):
            continue
        try:
            touchdowns.append(Touchdown(play))
        except (KeyError, TypeError, ValueError):
            continue

    return touchdowns
