"""
This module provides access to ESPN's public NFL API.
"""

from typing import Any, Optional
import time
import random
import json

import requests

from src.logger import log

ESPN_API_URL     : str = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/"
SCOREBOARD_URL   : str = ESPN_API_URL + "scoreboard"
SUMMARY_URL      : str = ESPN_API_URL + "summary"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}

MAX_ATTEMPTS = 4
BASE_SLEEP = 0.4


def _sleep_backoff(attempt: int) -> None:
    """
    Wait before the next attempt. The delay doubles each time, plus a small random amount.
    """
    sleep_time = BASE_SLEEP * (2 ** (attempt - 1))
    sleep_time += random.uniform(0.05, 0.25)
    time.sleep(sleep_time)


def fetch_json(url: str, params: Optional[dict] = None) -> Optional[Any]:
    """
    Fetch JSON from the given URL, retrying with backoff on network and decode failures.
    Returns None if every attempt fails.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = requests.get(url, params=params, headers=BROWSER_HEADERS, timeout=10)
        except requests.exceptions.Timeout:
            log.error(f"Timeout occurred while pulling data from: {url}")
            _sleep_backoff(attempt)
            continue
        except requests.exceptions.ConnectionError:
            log.error(f"Connection error occurred while pulling data from: {url}")
            _sleep_backoff(attempt)
            continue

        if not resp.ok:
            log.error(f"HTTP {resp.status_code} while pulling data from: {url}")
            _sleep_backoff(attempt)
            continue

        try:
            return json.loads(resp.content.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            log.error(f"Decode error while pulling data from {url}: {e}")
            _sleep_backoff(attempt)
            continue

    log.error(f"All attempts to fetch data from {url} failed.")
    return None


def get_scoreboard(date: str) -> Optional[Any]:
    """
    Return the scoreboard JSON for the given date (YYYYMMDD).
    """
    return fetch_json(SCOREBOARD_URL, {"dates": date})


def get_summary(game_id: str) -> Optional[Any]:
    """
    Return the game summary JSON (header, scoring plays, box score) for the given game.
    """
    return fetch_json(SUMMARY_URL, {"event": game_id})
