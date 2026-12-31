"""
Tests for common utility functions.
"""

from src import utils


def test_strip_text_finds_score_line() -> None:
    text = "Kansas City Chiefs touchdown!\n\nBlah.\n\nKC: 13 | LV: 7\n#KCvsLV\n"
    assert utils.strip_text(text) == "KC: 13 | LV: 7"


def test_strip_text_three_letter_and_three_digit_scores() -> None:
    assert utils.strip_text("PHI: 0 | CHI: 106") == "PHI: 0 | CHI: 106"


def test_strip_text_without_score() -> None:
    assert utils.strip_text("no score here") == ""
