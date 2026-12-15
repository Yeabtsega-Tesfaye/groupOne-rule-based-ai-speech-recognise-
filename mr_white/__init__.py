"""Mr. White — rule-based conversational agent package extracted from Mr_White.ipynb."""

from .engine import (
    EMPTY_REPLIES,
    HELP_TEXT,
    IGNORED_UTTERANCES,
    MAX_HISTORY,
    RULES,
    new_session,
    normalize_text,
    pick,
    remember,
    reset_session,
    respond,
    session,
)
from .knowledge_base import (
    CRISIS_PATTERN,
    CRISIS_RESPONSE,
    EASTER_EGGS,
    FACTS,
    JOKES,
    SARCASM,
)
from .math_engine import solve_math
from .personality import (
    INTRO,
    MODES,
    PERSONALITIES,
    SIGNATURE_FAREWELL,
    detect_mode_command,
    say,
    set_mode,
)

__all__ = [
    "CRISIS_PATTERN",
    "CRISIS_RESPONSE",
    "EASTER_EGGS",
    "EMPTY_REPLIES",
    "FACTS",
    "HELP_TEXT",
    "IGNORED_UTTERANCES",
    "INTRO",
    "JOKES",
    "MAX_HISTORY",
    "MODES",
    "PERSONALITIES",
    "RULES",
    "SARCASM",
    "SIGNATURE_FAREWELL",
    "detect_mode_command",
    "new_session",
    "normalize_text",
    "pick",
    "remember",
    "reset_session",
    "respond",
    "say",
    "session",
    "set_mode",
    "solve_math",
]
