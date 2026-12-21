"""Ordered rule engine and respond() entrypoint (extracted from Section 7 of Mr_White.ipynb)."""

import datetime
import random
import re

from .knowledge_base import (
    CRISIS_PATTERN,
    CRISIS_RESPONSE,
    EASTER_EGGS,
    FACTS,
    JOKES,
    SARCASM,
)
from .math_engine import solve_math
from .personality import detect_mode_command, say, set_mode
from .state import (
    MAX_HISTORY,
    new_session,
    normalize_text,
    pick,
    remember,
    reset_session,
    session,
)

HELP_TEXT = (
    "I can tell jokes, share strange facts, do basic math, tell the time and date, remember your name, "
    "and change personality. Everything else, you'll have to discover by experimenting."
)

EMPTY_REPLIES = [
    "I heard nothing. Dramatic silence is my specialty, but I still need words to work with.",
    "Was that a sentence, or did a mouse walk across the keyboard?",
    "Silence received. Brilliant. Very minimalist.",
]

IGNORED_UTTERANCES = {"the", "a", "uh", "um", "huh", "hmm", "oh", "ah", "mm"}

WAKE_PATTERN = re.compile(r"\b(?:mr|mister) white\b")


def strip_wake(norm):
    """Remove the name 'Mr. White' so rules see only the actual request."""
    return re.sub(r"\s+", " ", WAKE_PATTERN.sub(" ", norm)).strip()


def word_count(norm):
    return len(norm.split())


def last_line(state, speaker):
    """Most recent history line spoken by `speaker` ('you' or 'mr_white'), or None."""
    for who, text in reversed(state["history"]):
        if who == speaker:
            return text
    return None


# ---------- helpers that produce entertainment responses ----------
def tell_joke(state):
    state["jokes_told"] += 1
    state["last_topic"] = "joke"
    return f"{say('joke_intro', state)} {pick('joke', JOKES, state)}"


def tell_fact(state):
    state["facts_told"] += 1
    state["last_topic"] = "fact"
    return f"{say('fact_intro', state)} {pick('fact', FACTS, state)}"


def run_surprise(state):
    """'Surprise me': randomly choose a joke, a fact, a sarcastic line or an easter egg."""
    kind = random.choice(["joke", "fact", "sarcasm", "egg"])
    if kind == "joke":
        return "Surprise! " + tell_joke(state)
    if kind == "fact":
        return "Surprise! " + tell_fact(state)
    if kind == "sarcasm":
        return "Surprise! " + pick("sarcasm", SARCASM, state)
    egg = random.choice([e for e in EASTER_EGGS if e["responses"]])
    return "Surprise! " + pick(f"egg.{egg['name']}", egg["responses"], state)


# ---------- the rules (each returns a string or None) ----------
def rule_crisis(norm, raw, state):
    return CRISIS_RESPONSE if re.search(CRISIS_PATTERN, norm) else None


FAREWELL_PATTERN = re.compile(
    r"\b(goodbye|bye|farewell|see you|see ya|good night|talk to you later|im leaving|i am leaving)\b"
)
EXIT_PATTERN = re.compile(
    r"(?:please )?(?:exit|quit|stop|stop listening|shut down|end session)(?: please)?"
)


def rule_farewell(norm, raw, state):
    core = strip_wake(norm)
    if (FAREWELL_PATTERN.search(core) and word_count(core) <= 7) or EXIT_PATTERN.fullmatch(core):
        state["running"] = False
        return say("farewell", state)
    return None


def rule_mode_switch(norm, raw, state):
    mode = detect_mode_command(norm)
    if mode is None:
        return None
    set_mode(mode, state)
    return say("mode_on", state)


def rule_easter_egg(norm, raw, state):
    for egg in EASTER_EGGS:
        if re.search(egg["pattern"], norm):
            action = egg.get("action")
            if action == "secret_mode":
                set_mode("secret", state)
                return say("mode_on", state)
            if action == "surprise":
                return run_surprise(state)
            return pick(f"egg.{egg['name']}", egg["responses"], state)
    return None


NAME_PATTERN = re.compile(
    r"\b(?:my name is|my names|call me|you can call me|i am called|im called|people call me)\s+([a-z]+)"
)
NOT_NAMES = {
    "not", "a", "an", "the", "your", "also", "just", "very", "so", "going", "afraid", "sorry", "tired", "here"
}
NAME_QUERY = re.compile(
    r"\b(what is my name|whats my name|who am i|do you (?:know|remember) my name|remember my name)\b"
)


def rule_name_store(norm, raw, state):
    found = NAME_PATTERN.search(norm)
    if not found or found.group(1) in NOT_NAMES:
        return None
    name = found.group(1).capitalize()
    previous = state["name"]
    state["name"] = name
    if previous and previous != name:
        return f"So it's {name} now, not {previous}. Identity crises are healthy. Memory updated."
    return say("name_store", state, name=name)


def rule_name_recall(norm, raw, state):
    if not NAME_QUERY.search(norm):
        return None
    if state["name"]:
        return say("name_recall", state, name=state["name"])
    return say("name_missing", state)


def rule_session_memory(norm, raw, state):
    if re.search(r"\b(what|which) (mode|personality)\b|\bcurrent (mode|personality)\b", norm):
        return f"I'm currently in {state['mode']} mode."
    if re.search(r"\bwhat did i (just )?say\b|\bwhat was my last (message|sentence)\b", norm):
        previous = last_line(state, "you")
        return f"You said: '{previous}'." if previous else "You haven't said anything yet. Silence is a bold opening move."
    if re.search(r"\b(say that again|repeat that|what did you say)\b", norm):
        previous = last_line(state, "mr_white")
        return previous if previous else "I haven't said anything yet. Give me a moment to be brilliant."
    if re.search(
        r"\bhow many (times|things|questions)\b.*\b(talked|spoken|asked|said)\b|\bhow long have we been talking\b",
        norm,
    ):
        return f"This is turn {state['turns'] + 1} of our conversation, if you're counting. I am."
    return None


def rule_math(norm, raw, state):
    status, payload = solve_math(raw)                  # raw text: keeps symbols like x and the division sign
    if status == "ok":
        expression, result = payload
        return say("math_reply", state, expr=expression, result=result)
    if status == "zero":
        return say("math_zero", state)
    if status == "invalid":
        return say("math_invalid", state)
    return None


def rule_time_date(norm, raw, state):
    now = datetime.datetime.now()
    if re.search(r"\b(what time|the time|current time)\b", norm):
        return say("time_reply", state, time=now.strftime("%I:%M %p").lstrip("0"))
    if re.search(r"\b(the date|todays date|what day is it|what day is today|which day is it)\b", norm):
        return say("date_reply", state, date=f"{now:%A}, {now.day} {now:%B %Y}")
    return None


def rule_roast(norm, raw, state):
    if re.search(r"\b(roast me|insult me|say something sarcastic|say something mean)\b", norm):
        return pick("sarcasm", SARCASM, state)
    return None


MORE_PATTERN = re.compile(r"\b(another one|another|one more|more|again|next one)\b")


def rule_more(norm, raw, state):
    core = strip_wake(norm)
    if state.get("prev_topic") and MORE_PATTERN.search(core) and word_count(core) <= 4:
        return tell_joke(state) if state["prev_topic"] == "joke" else tell_fact(state)
    return None


def rule_joke(norm, raw, state):
    if re.search(r"\b(joke|jokes|funny|make me laugh|humou?r)\b", norm):
        return tell_joke(state)
    return None


def rule_fact(norm, raw, state):
    if re.search(r"\b(fact|facts|did you know|teach me something|something (interesting|weird|strange|cool|new))\b", norm):
        return tell_fact(state)
    return None


def rule_about_me(norm, raw, state):
    if re.search(
        r"\b(who|what) are you\b|\bwhat is your name\b|\bwhats your name\b|\btell me about yourself\b"
        r"|\bintroduce yourself\b|\bwho is mr white\b",
        norm,
    ):
        return say("about_me", state)
    return None


def rule_help(norm, raw, state):
    if (
        re.search(r"\bwhat can you do\b|\bwhat are your (commands|abilities|features)\b", norm)
        or strip_wake(norm) in ("help", "help me")
    ):
        return HELP_TEXT
    return None


def rule_how_are_you(norm, raw, state):
    if re.search(r"\bhow are you\b|\bhow do you feel\b|\bhows it going\b|\bwhats up\b", norm):
        return say("how_are_you", state)
    return None


_FEEL = (
    r"\b(?:im|i am|i feel|feeling|i feel so|i have been feeling)\s+"
    r"(?:(?:so|very|really|quite|a bit|kind of|super|extremely)\s+)?"
)
_AFTER = r"\b(?!\s+(?:at|with|for|in)\b)"          # "i am good AT math" is not an emotion
EMOTION_RULES = [
    ("lonely",   re.compile(_FEEL + r"(?:lonely|alone)" + _AFTER)),
    ("sad",      re.compile(_FEEL + r"(?:sad|depressed|down|upset|unhappy|miserable|heartbroken|crying)" + _AFTER)),
    ("angry",    re.compile(_FEEL + r"(?:angry|mad|furious|annoyed|irritated|frustrated)" + _AFTER)),
    ("tired",    re.compile(_FEEL + r"(?:tired|exhausted|sleepy|drained|burned out|burnt out)" + _AFTER)),
    ("stressed", re.compile(_FEEL + r"(?:stressed|anxious|overwhelmed|worried|nervous|scared|panicking)" + _AFTER)),
    ("stressed", re.compile(r"\bi have (?:an |a )?(?:exam|test|deadline|presentation|interview)\b")),
    ("bored",    re.compile(_FEEL + r"bored" + _AFTER)),
    ("happy",    re.compile(_FEEL + r"(?:happy|great|good|excited|awesome|amazing|fantastic|wonderful)" + _AFTER)),
]


def rule_emotion(norm, raw, state):
    for category, pattern in EMOTION_RULES:
        if pattern.search(norm):
            return say(category, state)
    return None


def rule_thanks(norm, raw, state):
    return say("thanks", state) if re.search(r"\b(thanks|thank you|thx|cheers)\b", norm) else None


GREETING_PATTERN = re.compile(
    r"\b(hello|hi|hey|hiya|howdy|greetings|good (?:morning|afternoon|evening)|sup|yo)\b"
)


def rule_greeting(norm, raw, state):
    core = strip_wake(norm)
    if GREETING_PATTERN.search(core) and word_count(core) <= 6:
        return say("greeting", state)
    return None


# ---------- the ordered rule table ----------
RULES = [
    ("crisis",         rule_crisis),
    ("farewell",       rule_farewell),
    ("mode_switch",    rule_mode_switch),
    ("easter_egg",     rule_easter_egg),
    ("name_store",     rule_name_store),
    ("name_recall",    rule_name_recall),
    ("session_memory", rule_session_memory),
    ("math",           rule_math),
    ("time_date",      rule_time_date),
    ("roast",          rule_roast),
    ("more",           rule_more),
    ("joke",           rule_joke),
    ("fact",           rule_fact),
    ("about_me",       rule_about_me),
    ("help",           rule_help),
    ("how_are_you",    rule_how_are_you),
    ("emotion",        rule_emotion),
    ("thanks",         rule_thanks),
    ("greeting",       rule_greeting),
]


def respond(raw_text, state=None):
    """Main entry point. Takes recognised text, returns (rule_name, reply). No microphone involved."""
    state = session if state is None else state
    raw = (raw_text or "").strip()
    norm = normalize_text(raw)

    if not norm:
        return "empty", pick("engine.empty", EMPTY_REPLIES, state)

    state["prev_topic"] = state["last_topic"]       # remember what we talked about last turn ...
    state["last_topic"] = None                      # ... joke/fact handlers set it again if relevant

    rule_name, reply = "fallback", None
    for name, rule in RULES:
        reply = rule(norm, raw, state)
        if reply is not None:
            rule_name = name
            break
    if reply is None:
        reply = say("fallback", state, text=raw)

    state["turns"] += 1
    remember("you", raw, state)
    remember("mr_white", reply, state)
    return rule_name, reply


__all__ = [
    "EMPTY_REPLIES",
    "EMOTION_RULES",
    "EXIT_PATTERN",
    "FAREWELL_PATTERN",
    "GREETING_PATTERN",
    "HELP_TEXT",
    "IGNORED_UTTERANCES",
    "MAX_HISTORY",
    "MORE_PATTERN",
    "NAME_PATTERN",
    "NAME_QUERY",
    "NOT_NAMES",
    "RULES",
    "WAKE_PATTERN",
    "last_line",
    "new_session",
    "normalize_text",
    "pick",
    "remember",
    "reset_session",
    "respond",
    "rule_about_me",
    "rule_crisis",
    "rule_easter_egg",
    "rule_emotion",
    "rule_fact",
    "rule_farewell",
    "rule_greeting",
    "rule_help",
    "rule_how_are_you",
    "rule_joke",
    "rule_math",
    "rule_mode_switch",
    "rule_more",
    "rule_name_recall",
    "rule_name_store",
    "rule_roast",
    "rule_session_memory",
    "rule_thanks",
    "rule_time_date",
    "run_surprise",
    "session",
    "strip_wake",
    "tell_fact",
    "tell_joke",
    "word_count",
]
