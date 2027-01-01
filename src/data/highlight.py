"""
This module defines a highlight object.
"""

from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

from src.data.game_data import GameData
from src.data.touchdown import Kind, Touchdown, strip_extra_point
from src.output import templates
from src.logger import log

# maximum post length, shared by Twitter and Bluesky outputters
MAX_LENGTH : int = 240

# Failed posts are retried after a delay that doubles each time, up to a maximum number of attempts.
# Every attempt downloads the video again and spends API credits, so don't retry indefinitely.
MAX_POST_ATTEMPTS : int       = 5
RETRY_DELAY       : timedelta = timedelta(minutes=1)

# Attempts allowed when at least one output already has the post
MAX_PARTIAL_ATTEMPTS : int = 3


def article(number : int) -> str:
    """
    Return the indefinite article for the given number ("an 8-yard", "a 9-yard").
    """
    if str(number).startswith("8") or number in (11, 18):
        return "an"
    return "a"


# pylint: disable=too-many-instance-attributes
class Highlight:
    """
    This class defines a touchdown highlight.
    """

    def __init__(self, game_data : GameData, touchdown : Touchdown) -> None:
        """
        Create a highlight for a touchdown that has not been posted yet.
        """
        self.game_data  : GameData                            = game_data
        self.touchdown  : Touchdown                           = touchdown
        self.video      : Optional[str]                       = None
        self.post_id    : Dict[str, Optional[Dict[str, str]]] = {}
        self.is_pending : bool                                = False
        self.first_seen : datetime                            = datetime.now(timezone.utc)
        self.failures   : int                                 = 0
        self.retry_at   : Optional[datetime]                  = None
        # Attempts where only some of the outputs were posted to successfully
        self.partial_attempts : int = 0


    @property
    def id(self) -> str:
        """
        Return the ID of the scoring play for this highlight.
        """
        return self.touchdown.id


    def __str__(self) -> str:
        """
        Return a string representing the highlight.
        """
        return "Highlight: " + self.id


    def record_failure(self) -> None:
        """
        Record a failed post attempt and schedule the next retry, if there are attempts left.
        """
        self.failures += 1
        if self.has_given_up():
            log.error("Giving up on " + str(self) + " after " + str(self.failures)
                      + " failed post attempts.")
            return
        self.retry_at = datetime.now(timezone.utc) + RETRY_DELAY * 2 ** (self.failures - 1)
        log.info("Will retry " + str(self) + " at " + str(self.retry_at))


    def record_partial_failure(self) -> bool:
        """
        Record that only some outputs were posted to. Returns whether to retry the others: they may
        be unavailable for a long time (for example, out of API credits), so not forever.
        """
        self.partial_attempts += 1
        if self.partial_attempts >= MAX_PARTIAL_ATTEMPTS:
            return False
        self.retry_at = datetime.now(timezone.utc) + RETRY_DELAY
        return True


    def has_given_up(self) -> bool:
        """
        Return a boolean indicating whether or not we've stopped retrying this highlight.
        """
        return self.failures >= MAX_POST_ATTEMPTS


    def is_retry_due(self) -> bool:
        """
        Return a boolean indicating whether or not enough time has passed since the last failure.
        """
        return self.retry_at is None or datetime.now(timezone.utc) >= self.retry_at


    def _values(self) -> Dict[str, object]:
        """
        Return the values that can be used in the text of a post.
        """
        touchdown = self.touchdown
        team      = self.game_data.get_team(touchdown.team_id)
        yards     = touchdown.yards if touchdown.yards is not None else 0
        return {
            "team":        team.location if team else "",
            "player":      touchdown.player,
            "passer":      touchdown.passer,
            "yards":       yards,
            "yard_word":   "yard" if abs(yards) == 1 else "yards",
            "article":     article(yards),
            "play":        touchdown.play_name,
            "description": strip_extra_point(touchdown.text),
            "time":        touchdown.time_string,
            "home_team":   self.game_data.home.abbreviation,
            "away_team":   self.game_data.away.abbreviation,
            "home_score":  touchdown.home_score,
            "away_score":  touchdown.away_score,
            "hashtags":    self.game_data.hashtags,
        }


    def get_footer(self) -> Optional[str]:
        """
        Return the score string only. We use this as an identifier for searching
        previous posts of this touchdown.
        """
        return templates.SCORE_TEMPLATE.format(**self._values())


    def get_post(self) -> Optional[str]:
        """
        Return the post text for this touchdown.
        """
        touchdown = self.touchdown

        if self.game_data.get_team(touchdown.team_id) is None:
            log.error("There is no team for this touchdown: " + str(touchdown))
            return None

        if touchdown.kind == Kind.UNKNOWN and touchdown.text == "":
            log.error("Could not determine touchdown details. Delaying post.")
            return None

        values = self._values()

        if touchdown.kind == Kind.PASSING:
            description = templates.PASSING_TEMPLATE.format(**values)
        elif touchdown.kind == Kind.RUSHING:
            description = templates.RUSHING_TEMPLATE.format(**values)
        elif touchdown.kind == Kind.OTHER:
            description = templates.OTHER_TEMPLATE.format(**values)
        elif touchdown.kind == Kind.END_ZONE:
            description = templates.END_ZONE_TEMPLATE.format(**values)
        else:
            description = templates.UNKNOWN_TEMPLATE.format(**values)

        header = templates.TOUCHDOWN_HEADER_TEMPLATE.format(**values)
        footer = templates.FOOTER_TEMPLATE.format(**values)
        text   = header + description + footer

        # Drop the team hashtags, keeping only the matchup tag, if the post is too long.
        if len(text) > MAX_LENGTH:
            values["hashtags"] = str(values["hashtags"]).split(" ", maxsplit=1)[0]
            text = header + description + templates.FOOTER_TEMPLATE.format(**values)

        return text
