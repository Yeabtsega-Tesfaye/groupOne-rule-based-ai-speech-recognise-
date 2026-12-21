"""Tests for shuffle-bag selection and text normalization."""

import pytest

from core.engine import normalize_text, pick, reset_session


@pytest.fixture(autouse=True)
def clean_session():
    reset_session()
    yield
    reset_session()


def test_shuffle_bag_never_repeats_consecutively():
    draws = [pick("test.bag", ["a", "b", "c"]) for _ in range(300)]
    assert all(x != y for x, y in zip(draws, draws[1:]))
    assert set(draws) == {"a", "b", "c"}


def test_normalize_text_strips_punctuation_and_apostrophes():
    assert normalize_text("Mr. White, what's up?!") == "mr white whats up"
