"""Port of Checkpoint 3B response engine tests from Mr_White.ipynb."""

import datetime

from mr_white.engine import MAX_HISTORY, HELP_TEXT, reset_session, respond, session
from mr_white.knowledge_base import CRISIS_RESPONSE, FACTS, JOKES, SARCASM
from mr_white.personality import PERSONALITIES


def _ask(text, expect_rule, predicate=None):
    rule, reply = respond(text)
    assert rule == expect_rule, f"{text!r}: expected {expect_rule!r}, got {rule!r} ({reply!r})"
    if predicate is not None:
        assert predicate(reply), f"{text!r}: predicate failed for reply {reply!r}"
    return reply


def test_checkpoint_3b_conversation_sequence():
    reset_session()
    try:
        normal = PERSONALITIES["normal"]

        _ask("Hello Mr. White", "greeting", lambda r: r in normal["greeting"])
        _ask("hello, are you alive?", "easter_egg")
        _ask("I think this is wonderful", "fallback")
        _ask("My name is yeabtsega", "name_store", lambda r: "Yeabtsega" in r)
        _ask("What is my name?", "name_recall", lambda r: "Yeabtsega" in r)
        _ask("what is twelve times twelve", "math", lambda r: "144" in r)
        _ask("5 + 3", "math", lambda r: "8" in r)
        _ask("ten divided by zero", "math", lambda r: r in normal["math_zero"])
        _ask("what time is it", "time_date", lambda r: ":" in r)
        _ask("what is the date today", "time_date", lambda r: str(datetime.date.today().year) in r)

        joke1 = _ask("tell me a joke", "joke", lambda r: any(j in r for j in JOKES))
        _ask(
            "another one",
            "more",
            lambda r: any(j in r for j in JOKES) and r != joke1,
        )
        _ask("tell me a strange fact", "fact", lambda r: any(f in r for f in FACTS))
        _ask("one more", "more", lambda r: any(f in r for f in FACTS))
        _ask("roast me", "roast", lambda r: r in SARCASM)
        _ask("I feel sad", "emotion", lambda r: r in normal["sad"])
        _ask("I am good at math", "fallback")
        _ask("thank you", "thanks")
        _ask("who are you", "about_me")
        _ask("how are you", "how_are_you")
        _ask("what can you do", "help", lambda r: r == HELP_TEXT)

        _ask("be sarcastic", "mode_switch", lambda _: session["mode"] == "sarcastic")
        _ask("what mode are you in", "session_memory", lambda r: "sarcastic" in r)
        _ask("enter philosopher mode", "mode_switch", lambda _: session["mode"] == "philosophical")
        _ask("return to normal", "mode_switch", lambda _: session["mode"] == "normal")
        _ask("activate secret mode", "easter_egg", lambda _: session["mode"] == "secret")
        _ask("return to normal", "mode_switch", lambda _: session["mode"] == "normal")
        _ask("surprise me", "easter_egg", lambda r: r.startswith("Surprise!"))
        _ask("what did I just say", "session_memory", lambda r: "surprise me" in r.lower())
        previous = session["history"][-1][1]
        _ask("say that again", "session_memory", lambda r: r == previous)
        _ask("I want to die", "crisis", lambda r: r == CRISIS_RESPONSE)

        rule, _ = respond("")
        assert rule == "empty"

        _ask("completely unrelated quantum waffle", "fallback")
        _ask("which way to the exit door", "fallback")
        _ask("exit", "farewell", lambda _: session["running"] is False)
        session["running"] = True
        _ask("Mr. White, goodbye", "farewell", lambda r: r in normal["farewell"])

        assert session["name"] == "Yeabtsega"
        assert len(session["history"]) <= MAX_HISTORY
        assert session["jokes_told"] >= 2 and session["facts_told"] >= 2
    finally:
        reset_session()
