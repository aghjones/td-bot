"""
Shared test configuration.

Importing src.output connects to Twitter with the credentials in config/.env. Block all network
access before anything is imported so that a test can never send a real post.
"""

import socket

import pytest
import requests


def _blocked(*_args, **_kwargs):
    """
    Fail like a lost connection, so that tests never reach the network.
    """
    raise requests.exceptions.ConnectionError("Network access is blocked during tests")


requests.sessions.Session.request = _blocked  # type: ignore[method-assign]
socket.create_connection = _blocked  # type: ignore[assignment]

# pylint: disable=wrong-import-position

from src.logger import log

# Keep test output out of bot.log, which a running bot may be writing to.
log.logger.removeHandler(log.file_handler)
log.file_handler.close()
# Starting a day rotates the log, which would replace the real bot.log and bot.log.1.
log.flush = lambda: None  # type: ignore[method-assign]

# Bot settings that may be set in a developer's config/.env and must not change test behaviour.
SETTINGS = (
    "OUTPUTS",
    "VIDEO_SOURCE",
    "POST_WITHOUT_VIDEO_AFTER_MINUTES",
    "YTDLP_AUTO_UPDATE",
    "START_DELAY_SECONDS",
    "DASHBOARD_TOKEN",
)


@pytest.fixture(autouse=True)
def clear_settings(monkeypatch) -> None:
    """
    Run every test with default settings.
    """
    for name in SETTINGS:
        monkeypatch.delenv(name, raising=False)
    # Never upgrade the real yt-dlp from a test.
    monkeypatch.setenv("YTDLP_AUTO_UPDATE", "false")
