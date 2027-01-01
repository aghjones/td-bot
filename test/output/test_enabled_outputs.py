"""
Tests for choosing outputs with the OUTPUTS environment variable.
"""

from src.output.output import get_enabled_outputs


def test_defaults_to_all_outputs(monkeypatch) -> None:
    """
    Check that every output is used when OUTPUTS is not set.
    """
    monkeypatch.delenv("OUTPUTS", raising=False)
    assert get_enabled_outputs() == ["bluesky", "twitter"]


def test_twitter_only(monkeypatch) -> None:
    """
    Check that OUTPUTS can limit the bot to Twitter, ignoring spaces and capital letters.
    """
    monkeypatch.setenv("OUTPUTS", " Twitter ")
    assert get_enabled_outputs() == ["twitter"]


def test_unknown_outputs_are_ignored(monkeypatch) -> None:
    """
    Check that unknown names in OUTPUTS are ignored.
    """
    monkeypatch.setenv("OUTPUTS", "twitter,mastodon")
    assert get_enabled_outputs() == ["twitter"]
