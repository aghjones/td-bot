"""
Tests for downloading videos and updating yt-dlp. The yt-dlp and pip processes are mocked.
"""

import subprocess
import sys
from unittest.mock import MagicMock, patch

from src.output import video

URL = "https://www.nfl.com/videos/mclaughlin-breaks-multiple-tackles-on-impressive-28-yard-td-run"


def completed(returncode : int = 0, stdout : str = "", stderr : str = "") -> MagicMock:
    result = MagicMock()
    result.returncode = returncode
    result.stdout = stdout
    result.stderr = stderr
    return result


def test_download_runs_ytdlp_in_a_separate_process(tmp_path) -> None:
    filename = str(tmp_path / "clip.mp4")

    def run(command, **_kwargs):
        with open(filename, "wb") as file:
            file.write(b"video")
        return completed()

    with patch("src.output.video.subprocess.run", side_effect=run) as mock:
        assert video.download_file(URL, filename)

    command = mock.call_args.args[0]
    assert command[:3] == [sys.executable, "-m", "yt_dlp"]
    assert command[-1] == URL
    assert command[command.index("--output") + 1] == filename


def test_download_failure(tmp_path) -> None:
    with patch("src.output.video.subprocess.run",
               return_value=completed(1, stderr="ERROR: [NFL] Unable to download")):
        assert not video.download_file(URL, str(tmp_path / "clip.mp4"))


def test_download_without_output_file(tmp_path) -> None:
    with patch("src.output.video.subprocess.run", return_value=completed()):
        assert not video.download_file(URL, str(tmp_path / "clip.mp4"))


def test_download_timeout(tmp_path) -> None:
    with patch("src.output.video.subprocess.run",
               side_effect=subprocess.TimeoutExpired("yt_dlp", 300)):
        assert not video.download_file(URL, str(tmp_path / "clip.mp4"))


def test_update_upgrades_ytdlp(monkeypatch) -> None:
    monkeypatch.setenv("YTDLP_AUTO_UPDATE", "true")
    with patch("src.output.video.subprocess.run",
               side_effect=[completed(), completed(stdout="2026.10.01")]) as mock:
        video.update_downloader()
    pip_command = mock.call_args_list[0].args[0]
    assert pip_command[:4] == [sys.executable, "-m", "pip", "install"]
    assert "--upgrade" in pip_command and pip_command[-1] == "yt-dlp"


def test_update_failure_is_not_fatal(monkeypatch) -> None:
    monkeypatch.setenv("YTDLP_AUTO_UPDATE", "true")
    with patch("src.output.video.subprocess.run", return_value=completed(1, stderr="no network")):
        video.update_downloader()


def test_update_can_be_disabled(monkeypatch) -> None:
    monkeypatch.setenv("YTDLP_AUTO_UPDATE", "false")
    with patch("src.output.video.subprocess.run") as mock:
        video.update_downloader()
    mock.assert_not_called()
