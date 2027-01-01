"""
This module finds touchdown highlight videos on NFL.com.

Each game's page on NFL.com (e.g. nfl.com/games/steelers-at-browns-2026-reg-4) embeds the game's
highlight clips, and every in-game clip lists the plays it shows in "playIds". These are the same
play numbers ESPN uses: ESPN's scoring play ID is its game ID followed by the play number (play
1085 of ESPN game 401872964 is 4018729641085). That lets a touchdown be matched to its clip
exactly, without guessing from player names.

The game page is public and needs no credentials. Clips are downloaded from their NFL.com page by
yt-dlp, which handles NFL.com's authentication itself.
"""

import json
import re
import threading
import time
from typing import Any, Dict, List, Optional, Set

import requests

from src.data.game_data import GameData
from src.data.team import Team
from src.data.touchdown import Touchdown
from src.logger import log
from src.video.source import VideoSource

GAME_PAGE_URL        : str   = "https://www.nfl.com/games/{away}-at-{home}-{season}-{type}-{week}"
VIDEO_PAGE_URL       : str   = "https://www.nfl.com/videos/"
REQUEST_TIMEOUT      : float = 15
LIST_REFRESH_SECONDS : float = 30
MAXIMUM_OBJECT_SIZE  : int   = 20000  # characters to search back for the start of a clip object
IN_GAME_HIGHLIGHT    : str   = "In Game Highlight"

# ESPN season type to the season type in NFL.com game page addresses
SEASON_TYPES : Dict[int, str] = {1: "pre", 2: "reg", 3: "post"}

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
}

PAGE_DATA_RE = re.compile(r"self\.__next_f\.push\(")
PLAY_IDS_RE  = re.compile(r'"playIds":')


def play_number(game_data : GameData, touchdown : Touchdown) -> Optional[str]:
    """
    Return the NFL play number for the touchdown, from its ESPN scoring play ID.
    """
    if touchdown.id.startswith(game_data.id) and len(touchdown.id) > len(game_data.id):
        return str(int(touchdown.id[len(game_data.id):]))
    return None


def video_url(video : Dict[str, Any]) -> Optional[str]:
    """
    Return the NFL.com page for the given video, which yt-dlp can download.
    """
    if video.get("webLink"):
        return video["webLink"]
    if video.get("slug"):
        return VIDEO_PAGE_URL + video["slug"]
    return None


def team_slug(team : Team) -> str:
    """
    Return the team's nickname as it appears in NFL.com addresses ("49ers", "steelers").
    """
    return re.sub(r"[^a-z0-9]+", "-", team.team_name.lower()).strip("-")


def game_page_url(game_data : GameData) -> Optional[str]:
    """
    Return the NFL.com page for the given game.
    """
    season_type = SEASON_TYPES.get(game_data.season_type)
    if season_type is None:
        return None
    return GAME_PAGE_URL.format(away=team_slug(game_data.away), home=team_slug(game_data.home),
                                season=game_data.season, type=season_type, week=game_data.week)


def parse_game_page(html : str) -> List[Dict[str, Any]]:
    """
    Return the video clips embedded in an NFL.com game page.

    The page is a Next.js app that streams its data in self.__next_f.push([1, "..."]) calls. The
    strings are joined and decoded, then each JSON object with a "playIds" field is extracted.
    """
    decoder = json.JSONDecoder()

    chunks : List[str] = []
    for match in PAGE_DATA_RE.finditer(html):
        try:
            data, _ = decoder.raw_decode(html, match.end())
        except ValueError:
            continue
        if isinstance(data, list) and len(data) > 1 and isinstance(data[1], str):
            chunks.append(data[1])
    text = "".join(chunks)

    videos : Dict[str, Dict[str, Any]] = {}
    for match in PLAY_IDS_RE.finditer(text):
        # Walk back to the opening brace of the object that contains this field.
        position = match.start()
        while True:
            position = text.rfind("{", 0, position)
            if position < 0 or match.start() - position > MAXIMUM_OBJECT_SIZE:
                break
            try:
                video, _ = decoder.raw_decode(text, position)
            except ValueError:
                continue
            if isinstance(video, dict) and "playIds" in video:
                videos[str(video.get("id") or video.get("slug"))] = video
                break

    return list(videos.values())


class NflVideoSource(VideoSource):
    """
    Find touchdown highlight videos on NFL.com game pages.
    """

    def __init__(self) -> None:
        """
        Create a source with no clips listed or claimed yet.
        """
        self.videos      : Dict[str, List[Any]] = {}
        self.last_listed : Dict[str, float]     = {}
        self.claimed     : Set[str]             = set()
        self.lock        : threading.Lock       = threading.Lock()


    def name(self) -> str:
        """
        Return the name of this video source.
        """
        return "nfl"


    def _list_videos(self, url : str) -> List[Any]:
        """
        Return the videos on the given game page, refreshed at most once per interval.
        """
        now = time.monotonic()
        if now - self.last_listed.get(url, 0) < LIST_REFRESH_SECONDS:
            return self.videos.get(url, [])
        self.last_listed[url] = now

        try:
            response = requests.get(url, headers=BROWSER_HEADERS, timeout=REQUEST_TIMEOUT)
        except requests.exceptions.RequestException as err:
            log.error("NFL - could not load game page " + url + ": " + str(err))
            return self.videos.get(url, [])

        if not response.ok:
            log.error("NFL - game page " + url + " returned status " + str(response.status_code))
            return self.videos.get(url, [])

        videos = parse_game_page(response.text)
        if not videos:
            log.warning("NFL - no clips found on " + url + ". The page format may have changed.")
            return self.videos.get(url, [])

        self.videos[url] = videos
        return videos


    def find(self, game_data : GameData, touchdown : Touchdown) -> Optional[str]:
        """
        Return the address of the touchdown's NFL.com clip, or None if it is not available yet.
        """
        play = play_number(game_data, touchdown)
        if play is None:
            log.error("NFL - could not determine play number for " + str(touchdown))
            return None

        url = game_page_url(game_data)
        if url is None:
            log.error("NFL - unknown season type for game " + game_data.id)
            return None

        with self.lock:
            matches = [
                video for video in self._list_videos(url)
                if play in [str(p) for p in video.get("playIds") or []]
                and video_url(video) not in self.claimed
                and video_url(video) is not None
            ]
            if not matches:
                return None

            # Prefer the dedicated in-game clip over compilations that include the play.
            matches.sort(key=lambda video: (video.get("clipType") != IN_GAME_HIGHLIGHT,
                                            len(video.get("playIds") or [])))
            found = video_url(matches[0])
            if found is None:
                return None
            self.claimed.add(found)
            log.info("NFL - matched " + str(touchdown) + " to video: "
                     + str(matches[0].get("title") or found))
            return found
