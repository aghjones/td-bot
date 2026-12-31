"""
Tests for choosing outputs with the OUTPUTS environment variable.
"""

from src.output.output import get_enabled_outputs


def test_defaults_to_all_outputs(monkeypatch) -> None:
    monkeypatch.delenv("OUTPUTS", raising=False)
    assert get_enabled_outputs() == ["bluesky", "twitter"]


def test_twitter_only(monkeypatch) -> None:
    monkeypatch.setenv("OUTPUTS", " Twitter ")
    assert get_enabled_outputs() == ["twitter"]


def test_unknown_outputs_are_ignored(monkeypatch) -> None:
    monkeypatch.setenv("OUTPUTS", "twitter,mastodon")
    assert get_enabled_outputs() == ["twitter"]
