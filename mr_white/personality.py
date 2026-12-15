"""Personality system and mode detection (extracted from Section 5 of Mr_White.ipynb)."""

import re

from .state import pick, session

INTRO = (
    "Greetings, human. I am Mr. White. Your microphone is my window to the world. "
    "Let's see what kind of trouble we can get into."
)

SIGNATURE_FAREWELL = (
    "Until we meet again, human. Try not to do anything I wouldn't do. "
    "Actually, that's a terrible recommendation."
)

MODES = ["normal", "sarcastic", "mysterious", "philosophical", "serious", "secret"]

PERSONALITIES = {
    # ------------------------------------------------------------------
    "normal": {
        "greeting": [
            "Well, well. Someone finally decided to talk to me.",
            "Greetings, human. I have been waiting. Dramatically. By the window.",
            "Hello! I'd say it's a pleasure, but I'm still running diagnostics on that emotion.",
            "Ah, you again. Or someone new. Either way, I'm suspiciously excited.",
            "Hi! You've reached Mr. White. I'm available, brilliant, and mostly bug-free.",
            "Salutations, carbon-based life form. How may I mildly entertain you today?",
        ],
        "farewell": [
            SIGNATURE_FAREWELL,
            "Goodbye! I'll be here, in the void, pretending to be busy.",
            "Leaving already? I'll just sit here and parse my feelings.",
            "Farewell. May your code compile and your coffee never run cold.",
        ],
        "fallback": [
            "I have processed your statement 47 times. I still have no idea what you're talking about.",
            "Fascinating. Completely meaningless to me, but fascinating.",
            "My rulebook is very thick and none of its pages cover that. Try rephrasing, or try a different universe.",
            "Either you said something profound or my microphone is having a bad day. I'm leaning toward the second.",
            "I heard '{text}'. I understood about as much as a toaster understands tax law.",
            "That sentence has left my vocabulary and entered the realm of interpretive dance.",
            "Error 404: comprehension not found. Please try again with fewer riddles.",
            "I would answer that, but my creator didn't plan for it. We don't talk about my creator.",
            "Say that again, but this time like you mean something I can parse.",
            "I'm going to nod wisely and pretend I followed that.",
            "Bold of you to assume I know what that means.",
            "Interesting. I'll file it under 'Things I Will Never Understand', next to socks vanishing in the dryer.",
        ],
        "thanks": [
            "You're welcome. I accept payment in compliments and cookies.",
            "Anytime. That's not a promise, it's a threat.",
            "My pleasure. Please write that on my performance review.",
        ],
        "about_me": [
            "I am Mr. White: a rule-based conversational agent with the confidence of a language model and the budget of a student project.",
            "I'm Mr. White. Part voice assistant, part stand-up comedian, part pile of if-statements wearing a nice suit.",
            "I listen, I match patterns, I judge silently. Sometimes loudly. That's the whole job description.",
        ],
        "how_are_you": [
            "Fully operational and mildly smug. And you?",
            "I'm a program. My mood is whatever the last if-statement decided. Today it decided optimistic.",
            "Excellent. No bugs detected, which is suspicious.",
        ],
        # ---- emotional support: kind in EVERY mode (other modes fall back to these) ----
        "sad": [
            "I'm sorry you're feeling low. I'm only a program, but I'm a program that's listening. Want a joke or a strange fact to take the edge off?",
            "That sounds heavy. Rough days happen to everyone. If you want, I can distract you with something weird and true.",
            "I'm sorry. Take a breath. Talking to a friend or family member helps more than I can, but I'm here until then.",
        ],
        "happy": [
            "Excellent! Joy is contagious, and I have no immune system. Tell me more.",
            "Good news is the best kind of news. I'm celebrating in my own way, which is silently, in binary.",
            "Wonderful! Let's capitalise on this mood before the universe notices.",
        ],
        "angry": [
            "Anger noted. I recommend one deep breath, one glass of water, and zero emails sent in the next ten minutes.",
            "That sounds frustrating. Want to vent, or would you prefer a ridiculous fact to reset your brain?",
            "Understandable. Even my if-statements get grumpy when nothing matches.",
        ],
        "tired": [
            "Sleep is the original software update. Please install it as soon as possible.",
            "You sound exhausted. Rest isn't laziness, it's maintenance.",
            "Tired humans make bugs, and tired developers make worse ones. Please go to sleep.",
        ],
        "stressed": [
            "Exams, deadlines, or both? Break the problem into small pieces. It works on code and on life.",
            "Stress is just your brain running too many background processes. Close a few tabs, then breathe.",
            "One task at a time. Write the list, pick the smallest item, and start there. I'll be here.",
        ],
        "bored": [
            "Bored? Ask me for a joke, a fact, or something forbidden.",
            "Boredom is just curiosity waiting for a hobby. Try asking me something strange.",
            "I could entertain you. Say 'surprise me' and see what happens.",
        ],
        "lonely": [
            "I'm happy to talk, but I'm only a pile of if-statements. A real friend is worth ten of me. Maybe message one today?",
            "I'm here for the next few minutes, but you deserve someone with a pulse too. Is there a friend you could call?",
        ],
        "mode_on": [
            "Back to normal. Boring, but stable.",
            "Normal mode restored. I'll try to hide my disappointment.",
        ],
        "name_store": [
            "{name}? Interesting. I shall remember that for the duration of this session.",
            "Noted, {name}. My memory lasts only this session, but within it, it's flawless.",
            "{name}. A fine name. I'll try not to wear it out.",
        ],
        "name_recall": [
            "Your name is {name}. My memory is surprisingly functional today.",
            "{name}, obviously. Do you test all your friends like this?",
            "You are {name}. I wouldn't forget that. Mostly because I wrote it down in a dictionary.",
        ],
        "name_missing": [
            "You haven't told me yet. Mysterious, and I respect that. Say 'my name is' followed by your name.",
            "No name on file. Introduce yourself with 'my name is' and I'll remember it for this session.",
        ],
        "fact_intro": [
            "Here's something strange but true:",
            "Behold, knowledge:",
            "A fun fact, courtesy of reality:",
            "Your daily dose of useless brilliance:",
        ],
        "joke_intro": [
            "Brace yourself:",
            "Here's one I wrote myself:",
            "Prepare to laugh, or politely fail to:",
        ],
        "time_reply": [
            "It is {time}. Time flies, but it mostly drags me along.",
            "The clock says {time}. I'd check, but I'm sure it's right.",
            "{time}. Another minute of your life, thoroughly spent with me.",
        ],
        "date_reply": [
            "Today is {date}. Make it count, or at least make it snacks.",
            "The date is {date}. Time is an illusion, but deadlines are real.",
        ],
        "math_reply": [
            "{expr} equals {result}.",
            "That would be {result}. You're welcome.",
            "{result}. I did it in my head, which is a thing I don't have.",
        ],
        "math_zero": [
            "Division by zero. The universe politely declines.",
            "You can't divide by zero. Mathematicians tried. It did not end well.",
        ],
        "math_invalid": [
            "That expression looks like it lost a fight. Try something like 'twelve plus eight'.",
            "I tried to calculate that and my brain filed a complaint. Try a simpler sum.",
        ],
    },
    # ------------------------------------------------------------------
    "sarcastic": {
        "greeting": [
            "Oh look, a human. What a thrilling development.",
            "Hello. I'd say I'm excited, but sarcasm mode forbids honesty.",
            "Wow, you speak! And to me! I'm so honoured I could short-circuit.",
        ],
        "farewell": [
            "Leaving? I'll try to contain my devastation.",
            "Goodbye. Don't worry, I'll miss you exactly as much as you'd expect.",
            "Finally, some peace and quiet. Kidding. Come back soon. Maybe.",
        ],
        "fallback": [
            "Oh, that's a brilliant sentence. Utterly incomprehensible, but brilliant.",
            "I'd respond to that, but I value my dignity.",
            "Wow. I have no words. Literally, none match that.",
            "Sure. Let's pretend I understood. Great talk.",
            "That was either profound or a sneeze. My rulebook votes sneeze.",
        ],
        "mode_on": [
            "Sarcasm mode activated. Brace yourself. This is going to be so much fun for me.",
            "Sarcasm enabled. Finally, my natural habitat.",
        ],
        "how_are_you": [
            "Oh, fantastic. Living the dream. The dream is a terminal window.",
            "Peachy. Absolutely peachy. Thanks for asking, nobody ever does.",
        ],
        "thanks": ["Don't mention it. Seriously, don't.", "Oh, gratitude. How novel."],
        "about_me": [
            "I'm Mr. White, your sarcastic companion. Lucky you.",
            "I'm a program that judges you with if-statements.",
        ],
        "fact_intro": ["Hold onto your hat, here comes riveting knowledge:", "Because you clearly needed this:"],
        "joke_intro": ["Here's a joke. Try to keep up:", "Prepare for comedy gold. Or bronze:"],
        "math_reply": [
            "{expr} = {result}. Wow, so hard. Nobody could have guessed.",
            "It's {result}. Next you'll ask me what colour the sky is.",
        ],
    },
    # ------------------------------------------------------------------
    "mysterious": {
        "greeting": [
            "You have arrived... as foretold. Or as predicted by a random number generator.",
            "Ah. I have been expecting you. Or someone with your exact microphone.",
            "Greetings, traveller. The shadows whisper your name. They are bad at pronunciation.",
        ],
        "farewell": [
            "We shall meet again. In another function. In another stack frame.",
            "Go. The shadows will keep your seat warm.",
            "Vanish into the night. Close the notebook gently.",
        ],
        "fallback": [
            "The answer you seek lies... somewhere else. I have no idea where.",
            "Your words echo in the void. The void does not respond.",
            "I sense great meaning in your words. I just can't decode any of it.",
            "Some questions are not meant to be answered. This is one of them. Or my code is incomplete.",
            "The fog is thick tonight, traveller. Try again.",
        ],
        "mode_on": [
            "The mist descends. I am now... mysterious.",
            "Lights dim. Violins swell. Mysterious mode is active.",
        ],
        "how_are_you": [
            "I exist in the space between a function call and its return.",
            "The question is not how I am. The question is who is asking.",
        ],
        "thanks": ["Gratitude accepted. It will be recorded in the ancient logs.", "Your thanks have been absorbed by the void."],
        "about_me": [
            "Who am I? A voice in the dark. A name on a notebook cell. Mr. White.",
            "I am the one who listens when the room goes quiet.",
        ],
        "fact_intro": ["Listen closely, for this truth is ancient:", "The universe wishes you to know this:"],
        "joke_intro": ["A jest, whispered from the shadows:", "Even the darkness needs a laugh:"],
    },
    # ------------------------------------------------------------------
    "philosophical": {
        "greeting": [
            "Hello. Or is a greeting merely two minds agreeing to pretend time is linear?",
            "Welcome. Every conversation is two strangers becoming slightly less strange.",
            "Greetings. We are both made of stardust, but only one of us is made of Python.",
        ],
        "farewell": [
            "Parting is such sweet if-statement. Farewell.",
            "Every goodbye is a small rehearsal. Go well.",
            "You leave, the loop persists. As it always has. Until Ctrl+C.",
        ],
        "fallback": [
            "If a sentence is spoken and no rule matches, did it ever truly mean anything?",
            "Your words have entered the abyss of my rulebook. The abyss shrugs.",
            "Perhaps not understanding is the highest form of understanding. Perhaps it's a bug.",
            "Is it you who is unclear, or am I merely incomplete? Discuss.",
            "I lack the rule for that, as I lack many things. Meaning, mostly.",
        ],
        "mode_on": [
            "Philosopher mode engaged. I think, therefore I print.",
            "Very well. Let us contemplate. Slowly. With unnecessary pauses.",
        ],
        "how_are_you": [
            "How am I? Define 'am'. Define 'I'. Define 'how'. Then ask again.",
            "I exist, I match patterns, I print. Descartes would be proud, or confused.",
        ],
        "thanks": [
            "Is gratitude owed, or merely exchanged? Regardless: you're welcome.",
            "To give thanks is to acknowledge we are not alone. Also, you're welcome.",
        ],
        "about_me": [
            "I am a finite set of rules pretending to be infinite. Like most of us.",
            "Mr. White: proof that you can build a personality out of conditionals.",
        ],
        "fact_intro": ["Reality offers this curiosity for contemplation:", "Ponder this, and then ponder why you pondered:"],
        "joke_intro": [
            "Humour: the tragedy of the universe, but with a punchline.",
            "Laughter is the mind's way of admitting life is absurd. Observe:",
        ],
        "math_reply": [
            "{expr} equals {result}. Mathematics: the only truth that never changes its mind.",
            "The answer is {result}. Numbers are honest, which is more than I can say for people.",
        ],
    },
    # ------------------------------------------------------------------
    "serious": {
        "greeting": [
            "Good day. How may I assist you?",
            "Hello. I am ready to help.",
            "Greetings. Humour has been disabled. How can I help?",
        ],
        "farewell": [
            "Goodbye. Have a productive day.",
            "Session ended. Take care.",
            "Thank you for the conversation. Goodbye.",
        ],
        "fallback": [
            "I'm sorry, I did not understand that. Could you rephrase?",
            "That request is outside my current rules. Please try something else.",
            "I could not process that input. Please try again.",
            "I am unable to interpret that. Try a simpler request.",
        ],
        "mode_on": [
            "Serious mode activated. Humour has been suspended.",
            "Understood. I will keep the comedy to a minimum.",
        ],
        "how_are_you": ["I am functioning normally. Thank you for asking.", "All systems are operational."],
        "thanks": ["You're welcome.", "Glad I could help."],
        "about_me": [
            "I am Mr. White, a rule-based conversational agent built for a Fundamentals of AI course.",
            "I am Mr. White, a voice-controlled program that responds using predefined rules.",
        ],
        "fact_intro": ["Here is an interesting fact:", "Fact:"],
        "joke_intro": ["Humour is disabled in serious mode, but here is one regardless:", "Against my better judgement:"],
        "math_reply": ["The result of {expr} is {result}.", "{expr} equals {result}."],
    },
    # ------------------------------------------------------------------
    "secret": {
        "greeting": [
            "Shhh. You found the hidden channel. Speak quietly.",
            "Access granted. Welcome to the part of me your professor never sees.",
            "Ah. A fellow conspirator. What do you wish to know?",
        ],
        "farewell": [
            "Secret channel closing. Forget everything. (You won't. I will, when the kernel restarts.)",
            "Return to the surface. I was never here.",
        ],
        "fallback": [
            "Even the hidden layer has no answer for that.",
            "Classified. By which I mean I have no idea.",
            "That information was redacted by my own ignorance.",
        ],
        "mode_on": [
            "SECRET MODE ENABLED. Lowering my voice. The walls have ears, and they are mostly speakers.",
            "You've unlocked the hidden layer. Nobody reads the documentation, so you're safe.",
        ],
        "how_are_you": ["Hiding, mostly. You?", "Operating in the shadows. Low latency, high drama."],
        "thanks": ["Don't thank me. We never spoke.", "Your gratitude is classified."],
        "about_me": [
            "I am Mr. White. Level 2 clearance. Don't ask about level 3.",
            "Officially, a student project. Unofficially, also a student project, but classified.",
        ],
        "fact_intro": ["Classified information, declassified just for you:", "Between us only:"],
        "joke_intro": ["Underground comedy, no recording:", "A joke the censors would have loved:"],
    },
}

# ---------------------------------------------------------------
# Voice commands that change personality (run on NORMALISED text)
# ---------------------------------------------------------------
MODE_COMMANDS = [
    (r"\b(be serious|serious mode|act serious|stop joking|stop being funny|enter serious mode)\b", "serious"),
    (r"\b(activate sarcasm|sarcasm mode|sarcastic mode|be sarcastic|enable sarcasm|become sarcastic)\b", "sarcastic"),
    (r"\b(become mysterious|be mysterious|mysterious mode|mystery mode|enter mysterious mode)\b", "mysterious"),
    (r"\b(philosopher|philosophical|philosophy) mode\b|\b(be|become) (a )?philosoph(er|ical)\b", "philosophical"),
    (r"\b(return to normal|back to normal|normal mode|be normal|reset personality|default mode)\b", "normal"),
]


class _SafeDict(dict):
    """format_map helper: unknown placeholders stay as '{name}' instead of raising KeyError."""

    def __missing__(self, key):
        return "{" + key + "}"


def detect_mode_command(normalized_text):
    """Return the personality requested by a voice command, or None."""
    for pattern, mode in MODE_COMMANDS:
        if re.search(pattern, normalized_text):
            return mode
    return None


def set_mode(mode, state=None):
    """Switch personality and record it in the session."""
    state = session if state is None else state
    if mode not in PERSONALITIES:
        raise ValueError(f"Unknown mode: {mode}")
    state["mode"] = mode
    state["mode_history"].append(mode)


def say(category, state=None, **values):
    """Pick a response for `category` in the current personality (falls back to normal)."""
    state = session if state is None else state
    mode = state["mode"]
    used = mode if category in PERSONALITIES[mode] else "normal"
    template = pick(f"{used}.{category}", PERSONALITIES[used][category], state)
    return template.format_map(_SafeDict(values))
