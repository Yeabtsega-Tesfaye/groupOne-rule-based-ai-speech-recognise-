"""Session state, shuffle-bag selector, and text preprocessing (extracted from Section 4 of Mr_White.ipynb)."""

import random
import re

MAX_HISTORY = 20


def new_session():
    """Create a fresh memory dictionary for one run of Mr. White."""
    return {
        "name": None,
        "mode": "normal",
        "mode_history": ["normal"],
        "history": [],
        "decks": {},
        "last_pick": {},
        "turns": 0,
        "last_topic": None,
        "prev_topic": None,
        "jokes_told": 0,
        "facts_told": 0,
        "running": True,
    }


session = new_session()


def reset_session():
    """Reset memory in place so existing references to `session` stay valid."""
    session.clear()
    session.update(new_session())


def remember(speaker, text, state=None):
    """Append one line to the conversation history, keeping only the latest MAX_HISTORY."""
    state = session if state is None else state
    state["history"].append((speaker, text))
    del state["history"][:-MAX_HISTORY]


def pick(key, pool, state=None):
    """Return an item from `pool` without repeating until every item has been used (shuffle bag)."""
    state = session if state is None else state
    deck = state["decks"].get(key)
    if not deck:                                   # empty or missing -> refill
        deck = list(pool)
        random.shuffle(deck)
        last = state["last_pick"].get(key)
        if last is not None and len(deck) > 1 and deck[-1] == last:
            deck[0], deck[-1] = deck[-1], deck[0]  # never start the new bag with the last used item
        state["decks"][key] = deck
    choice = deck.pop()                            # take from the end
    state["last_pick"][key] = choice
    return choice


def normalize_text(text):
    """Clean recognised speech so that regex rules can match it reliably."""
    text = text.lower().strip()
    text = text.replace("'", "").replace("\u2019", "")         # what's -> whats
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)          # self-destruct -> self destruct
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)            # drop periods but keep 3.5
    text = re.sub(r"[^a-z0-9+\-*/().\s]", " ", text)           # punctuation -> space
    return re.sub(r"\s+", " ", text).strip()
