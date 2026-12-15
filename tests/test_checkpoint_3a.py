"""Port of Checkpoint 3A smoke tests from Mr_White.ipynb."""

import re

import pytest

from mr_white.engine import normalize_text, pick, reset_session
from mr_white.knowledge_base import (
    CRISIS_PATTERN,
    EASTER_EGGS,
    FACTS,
    JOKES,
    SARCASM,
)
from mr_white.math_engine import solve_math
from mr_white.personality import (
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


def test_knowledge_base_sizes_and_validity():
    assert len(JOKES) >= 20
    assert len(SARCASM) >= 20
    assert len(FACTS) >= 20
    assert len(EASTER_EGGS) >= 10
    assert len(set(JOKES)) == len(JOKES)
    assert len(set(FACTS)) == len(FACTS)
    assert all(egg["responses"] or egg.get("action") for egg in EASTER_EGGS)
    assert all(re.compile(egg["pattern"]) for egg in EASTER_EGGS)


def test_shuffle_bag_never_repeats_consecutively():
    draws = [pick("test.bag", ["a", "b", "c"]) for _ in range(300)]
    assert all(x != y for x, y in zip(draws, draws[1:]))
    assert set(draws) == {"a", "b", "c"}


def test_normalize_text_strips_punctuation_and_apostrophes():
    assert normalize_text("Mr. White, what's up?!") == "mr white whats up"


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


@pytest.mark.parametrize(
    ("spoken", "exp_status", "exp_result"),
    [
        ("what is five plus three", "ok", "8"),
        ("5 + 3", "ok", "8"),
        ("twelve times twelve", "ok", "144"),
        ("one hundred and twenty divided by four", "ok", "30"),
        ("what is ten minus fifteen", "ok", "-5"),
        ("seven divided by two", "ok", "3.5"),
        ("two point five times four", "ok", "10"),
        ("to plus to", "ok", "4"),
        ("five times for", "ok", "20"),
        ("negative five plus three", "ok", "-2"),
        ("three thousand two hundred fifty plus 750", "ok", "4000"),
        ("twenty-five multiplied by four", "ok", "100"),
        ("(2 + 3) * 4", "ok", "20"),
        ("what is 0.1 + 0.2", "ok", "0.3"),
        ("5 x 3", "ok", "15"),
        ("1000000 * 1000000", "ok", "1000000000000"),
        ("what is 100 divided by 8 please", "ok", "12.5"),
        ("ten divided by zero", "zero", None),
        ("5 / 0", "zero", None),
        ("five plus", "invalid", None),
        ("2 ** 8", "invalid", None),
        ("open the pod bay doors", "none", None),
        ("i have two cats", "none", None),
        ("i want to know the time", "none", None),
        ("__import__('os').system('ls')", "none", None),
    ],
)
def test_math_engine(spoken, exp_status, exp_result):
    status, payload = solve_math(spoken)
    result = payload[1] if status == "ok" else None
    assert status == exp_status
    assert result == exp_result
