"""
Builders for ESPN API payloads used in tests.
"""

from typing import Any, Dict, List

HOME_ID = "3"
AWAY_ID = "21"


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def scoring_play(play_id : str, text : str, team_id : str, home : int, away : int,
                 quarter : int = 1, clock : str = "8:47",
                 scoring_type : str = "touchdown",
                 type_text : str = "Passing Touchdown") -> Dict[str, Any]:
    """
    Return an ESPN scoring play.
    """
    return {
        "id": play_id,
        "type": {"text": type_text},
        "text": text,
        "homeScore": home,
        "awayScore": away,
        "period": {"number": quarter},
        "clock": {"displayValue": clock},
        "team": {"id": team_id},
        "scoringType": {"name": scoring_type},
    }


def summary(plays : List[Dict[str, Any]], state : str = "in",
            season_type : int = 2) -> Dict[str, Any]:
    """
    Return an ESPN game summary for an Eagles at Bears game.
    """
    return {
        "header": {
            "id": "401872963",
            "season": {"year": 2026, "type": season_type},
            "week": 3,
            "competitions": [{
                "date": "2026-09-29T00:15Z",
                "status": {"type": {"state": state}},
                "competitors": [
                    {"homeAway": "home", "team": {
                        "id": HOME_ID, "abbreviation": "CHI", "displayName": "Chicago Bears",
                        "location": "Chicago", "name": "Bears"}},
                    {"homeAway": "away", "team": {
                        "id": AWAY_ID, "abbreviation": "PHI",
                        "displayName": "Philadelphia Eagles",
                        "location": "Philadelphia", "name": "Eagles"}},
                ],
            }],
        },
        "scoringPlays": plays,
    }
