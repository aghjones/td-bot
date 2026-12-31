"""
This module contains functions for downloading, trimming, and normalizing videos.
"""

import os
import shutil
import subprocess
import sys
import time
from typing import Optional, Tuple

from moviepy.video.io.ffmpeg_tools import ffmpeg_extract_subclip
import imageio_ffmpeg
import pymediainfo

from src.logger import log

FFMPEG_PATH = imageio_ffmpeg.get_ffmpeg_exe()
# Where imageio-ffmpeg has no bundled binary (e.g. Alpine) it returns the bare name "ffmpeg".
# yt-dlp treats --ffmpeg-location as a path, so it would silently skip remuxing HLS downloads
# and leave an MPEG-TS stream in the .mp4 file, which Twitter fails to process.
if not os.path.isfile(FFMPEG_PATH):
    FFMPEG_PATH = shutil.which(FFMPEG_PATH) or FFMPEG_PATH
os.environ.setdefault("IMAGEIO_FFMPEG_EXE", FFMPEG_PATH)

MAXIMUM_DURATION=100 # seconds
MAXIMUM_SIZE=100000000 # bytes

VIDEO_FORMAT = (
    "bv*[ext=mp4][vcodec^=avc1][height<=1080]+ba[ext=m4a]"
    "/b[ext=mp4][height<=1080]"
    "/bv*[height<=1080]+ba"
    "/b"
)

DOWNLOAD_RETRY_DELAY_SECONDS = 10
DOWNLOAD_TIMEOUT_SECONDS = 300
UPDATE_TIMEOUT_SECONDS = 300
DELETE_RETRY_ATTEMPTS = 5
DELETE_RETRY_DELAY_SECONDS = 0.5


def update_downloader() -> None:
    """
    Upgrade yt-dlp to its latest release. yt-dlp's NFL.com support depends on credentials that
    NFL.com rotates, and new releases carry the current ones. Downloads run yt-dlp in a separate
    process, so an upgrade takes effect without restarting the bot. Disable with
    YTDLP_AUTO_UPDATE=false.
    """
    if os.getenv("YTDLP_AUTO_UPDATE", "true").strip().lower() in ("0", "false", "no", "off"):
        return

    log.info("Updating yt-dlp...")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", "--quiet",
             "--disable-pip-version-check", "yt-dlp"],
            capture_output=True, text=True, timeout=UPDATE_TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.TimeoutExpired) as err:
        log.error("Could not update yt-dlp: " + str(err))
        return

    if result.returncode != 0:
        log.error("Could not update yt-dlp: " + result.stderr.strip()[-500:])
        return

    try:
        version = subprocess.run([sys.executable, "-m", "yt_dlp", "--version"],
                                 capture_output=True, text=True, timeout=60, check=False)
        log.info("yt-dlp is up to date: " + version.stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        pass


def download_file(url : str, filename : str) -> bool:
    """
    Download the .mp4 from the given URL.
    """
    command = [
        sys.executable, "-m", "yt_dlp",
        "--output", filename,
        "--quiet", "--no-warnings", "--no-playlist",
        "--retries", "3",
        "--ffmpeg-location", FFMPEG_PATH,
        # Prefer H.264/AAC in an mp4 container, which Twitter and Bluesky both accept.
        "--format", VIDEO_FORMAT,
        "--merge-output-format", "mp4",
        url,
    ]

    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                timeout=DOWNLOAD_TIMEOUT_SECONDS, check=False)
    except (OSError, subprocess.TimeoutExpired) as err:
        log.error("Error occurred while attempting download: " + str(err))
        return False

    if result.returncode != 0 or not os.path.exists(filename):
        log.error("Download failed: " + (result.stderr.strip()[-500:] or "no output file"))
        return False
    return True

def download(url : str, filename : str) -> bool:
    """
    Download the .mp4 from the given URL. Retry up to five times if the download fails.
    Returns true when a file was downloaded successfully.
    """
    is_downloaded : bool = False
    max_attempts  : int  = 5

    # Attempt to download until the download is successful. Give up if we exceed the maximum
    # number of attempts.
    log.info("Attempting download from url: " + url)
    for _ in range(max_attempts):
        is_downloaded = download_file(url, filename)
        if is_downloaded:
            break
        time.sleep(DOWNLOAD_RETRY_DELAY_SECONDS)

    return is_downloaded


def trim(file : str, start : float, end : float) -> str:
    """
    Trim the video from the start time to the end time.
    """
    output_file : str = file.replace(".mp4", "_trimmed.mp4")
    ffmpeg_extract_subclip(file, start, end, output_file)
    return output_file


def get_duration(file : str) -> float:
    """
    Return the duration of the video in seconds.
    """
    media_info = pymediainfo.MediaInfo.parse(file)
    for track in media_info.tracks:
        if track.track_type == "Video":
            if track.duration is None:
                continue
            return float(track.duration) / 1000
    return 0


def get_aspect_ratio(file : str) -> Tuple[int, int]:
    """
    Return the (width, height) of the video, defaulting to 16:9 if it cannot be determined.
    """
    if os.path.exists(file):
        media_info = pymediainfo.MediaInfo.parse(file)
        for track in media_info.tracks:
            if track.track_type == "Video" and track.width and track.height:
                return int(track.width), int(track.height)
    return 16, 9


def get_size(file : str) -> int:
    """
    Return the size of the video in bytes.
    """
    return os.path.getsize(file)


def normalize_video(file : str):
    """
    Normalize the video by trimming it if it exceeds the maximum duration or size.
    """

    duration = get_duration(file)
    if duration > MAXIMUM_DURATION:
        log.error("Video exceeds maximum duration: " + str(duration))
        trimmed = trim(file, duration - MAXIMUM_DURATION, duration)
        os.remove(file)
        os.rename(trimmed, file)

    size = get_size(file)
    if size > MAXIMUM_SIZE:
        log.error("Video exceeds maximum size: " + str(size))
        # For now we just log an error, but we could compress this video in the future if needed.


def read(file : str) -> Optional[bytes]:
    """
    Read the contents of the file.
    """
    data = None
    if not os.path.exists(file):
        log.error("File does not exist: " + file)
        return None

    with open(file, 'rb') as f:
        data = f.read()

    return data


def remove(file : str) -> None:
    """
    Remove the file.
    """
    for attempt in range(1, DELETE_RETRY_ATTEMPTS + 1):
        try:
            os.remove(file)
            return
        except FileNotFoundError:
            # Another code path may have already removed the temp media.
            log.warning("File already removed: " + file)
            return
        except PermissionError as err:
            if attempt < DELETE_RETRY_ATTEMPTS:
                time.sleep(DELETE_RETRY_DELAY_SECONDS)
                continue
            # Cleanup failures should not terminate the posting thread.
            log.error("Failed to remove file: " + file + " - " + str(err))
            return
        except OSError as err:
            # Cleanup failures should not terminate the posting thread.
            log.error("Failed to remove file: " + file + " - " + str(err))
            return
