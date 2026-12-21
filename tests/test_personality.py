"""Tests for personality modes, fallback inheritance, and mode voice commands."""

import pytest

from core.engine import normalize_text, reset_session
from core.personality import (
    MODES,
    PERSONALITIES,
    detect_mode_command,
    say,
    set_mode,
)


@pytest.fixture(autouse=True)
def clean_session():
    reset_session()
    yield
    reset_session()


def test_personality_coverage_and_fallback():
    required = [
        "greeting", "farewell", "fallback", "thanks", "about_me", "how_are_you",
        "sad", "happy", "angry", "tired", "stressed", "bored", "lonely",
        "mode_on", "name_store", "name_recall", "name_missing", "fact_intro",
        "joke_intro", "time_reply", "date_reply", "math_reply", "math_zero",
        "math_invalid",
    ]
    assert all(c in PERSONALITIES["normal"] for c in required)
    assert set(MODES) == set(PERSONALITIES)
    assert say("sad") in PERSONALITIES["normal"]["sad"]

    set_mode("sarcastic")
    assert say("sad") in PERSONALITIES["normal"]["sad"]
    assert "Yeabtsega" in say("name_store", name="Yeabtsega")

    for mode in MODES:
        set_mode(mode)
        greeting = say("greeting")
        assert isinstance(greeting, str) and len(greeting) > 0


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("mr white be serious", "serious"),
        ("activate sarcasm", "sarcastic"),
        ("become mysterious", "mysterious"),
        ("enter philosopher mode", "philosophical"),
        ("return to normal", "normal"),
        ("what is the time", None),
    ],
)
def test_mode_commands(phrase, expected):
    assert detect_mode_command(normalize_text(phrase)) == expected
