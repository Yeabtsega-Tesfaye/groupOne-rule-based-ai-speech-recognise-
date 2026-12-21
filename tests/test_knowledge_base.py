"""Tests for static knowledge base lists, Easter egg patterns, and crisis rule."""

import re

import pytest

from core.engine import normalize_text
from core.knowledge_base import (
    CRISIS_PATTERN,
    EASTER_EGGS,
    FACTS,
    JOKES,
    SARCASM,
)


def test_knowledge_base_sizes_and_validity():
    assert len(JOKES) >= 20
    assert len(SARCASM) >= 20
    assert len(FACTS) >= 20
    assert len(EASTER_EGGS) >= 10
    assert len(set(JOKES)) == len(JOKES)
    assert len(set(FACTS)) == len(FACTS)
    assert all(egg["responses"] or egg.get("action") for egg in EASTER_EGGS)
    assert all(re.compile(egg["pattern"]) for egg in EASTER_EGGS)


def _match_egg(raw_text):
    text = normalize_text(raw_text)
    for egg in EASTER_EGGS:
        if re.search(egg["pattern"], text):
            return egg["name"]
    return None


@pytest.mark.parametrize(
    ("phrase", "expected"),
    [
        ("Activate secret mode.", "secret_mode"),
        ("Who is your creator?", "creator"),
        ("Do you dream?", "dream"),
        ("Are you alive?", "alive"),
        ("Tell me something forbidden.", "forbidden"),
        ("Open the matrix.", "matrix"),
        ("Are you watching me?", "watching"),
        ("Initiate self-destruction.", "self_destruct"),
        ("What is the ultimate question?", "ultimate_question"),
        ("Surprise me.", "surprise"),
        ("sudo make me a sandwich", "sudo"),
        ("do you love me", "love"),
        ("hello world", "hello_world"),
        ("what is the weather like", None),
    ],
)
def test_easter_egg_patterns(phrase, expected):
    assert _match_egg(phrase) == expected


def test_crisis_pattern():
    assert bool(re.search(CRISIS_PATTERN, normalize_text("I don't want to live anymore")))
    assert not re.search(CRISIS_PATTERN, normalize_text("this exam will kill me"))
