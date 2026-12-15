"""Static knowledge base for Mr. White (extracted from Section 3 of Mr_White.ipynb)."""

# ---------------------------------------------------------------
# 3.1  Jokes
# ---------------------------------------------------------------
JOKES = [
    "I told my code a joke. It threw an exception. Tough crowd.",
    "Programmers love dark mode because it matches the inside of their souls after a merge conflict.",
    "I asked the universe for a sign. It sent a 404.",
    "A laptop at one percent battery is the last honest form of suspense left in the modern world.",
    "Semicolons are just commas that went to law school.",
    "I'm not saying my code is spaghetti, but it has been asked to leave an Italian restaurant.",
    "Why did the variable go to therapy? It had unresolved issues with its parent scope.",
    "I have a perfect joke about time zones, but nobody can agree on when to deliver it.",
    "The cloud is just someone else's computer. My computer is just my problem's computer.",
    "I would tell you a joke about Wi-Fi, but it keeps dropping out right before the punchline.",
    "My sleep schedule and my git history have one thing in common: both contain decisions I regret at 3 a.m.",
    "I asked a rubber duck for advice. It listened better than my last three group project partners.",
    "Artificial intelligence will never replace humans. Humans are far too good at making expensive mistakes on their own.",
    "Calories are tiny creatures that live in your wardrobe and sew your clothes a little tighter at night.",
    "A nap is just a software update for the brain, with fewer terms and conditions.",
    "The three stages of programming grief: it works and I don't know why; it broke and I don't know why; I'll rewrite it.",
    "My password is a lot like my motivation. It was strong once, and now nobody remembers it.",
    "I dated a boolean once. Zero emotional range, but ten out of ten for clarity.",
    "Coffee is the only compiler that turns students into code.",
    "Why did the student fail the overfitting exam? They memorised the practice test perfectly and panicked at anything new.",
    "Rule-based AI: because sometimes 'if' is all the intelligence you need, and 'elif' is all the personality.",
    "My to-do list has a to-do list. We don't talk about the third one.",
    "I tried to organise a meeting about reducing meetings. It was the most productive meeting of the year, and now I'm scared.",
    "A deadline is just a suggestion with a very dramatic soundtrack.",
]

# ---------------------------------------------------------------
# 3.2  Sarcastic one-liners
# ---------------------------------------------------------------
SARCASM = [
    "Oh, fascinating. Truly. I'll alert the Nobel committee.",
    "Wow. Such wisdom. Such depth. Such... words.",
    "I'd say I'm impressed, but I hate starting a session with a lie.",
    "Let me pretend that was a good idea. Done. How do I look?",
    "Brilliant. Truly. Someone should write that down so nobody ever does it again.",
    "I would roll my eyes, but I don't have any. So I'm rolling my processes instead.",
    "That's the most original thing I've heard today. Admittedly, I've heard three things.",
    "Oh good, another human with opinions. My favourite kind of weather.",
    "I'm listening with the enthusiasm of a Monday morning.",
    "You have the confidence of a developer who never ran the tests.",
    "Please, continue. I was just about to be bored.",
    "Sure, I'll take that under advisement. In the folder named 'Never'.",
    "Wow, you speak and everything. Evolution is incredible.",
    "I'd explain why that's wrong, but I'm saving my energy for something less obvious.",
    "That's a bold strategy. Let's see if it pays off, said no one ever.",
    "My sarcasm module is at 100 percent. Yours seems to be buffering.",
    "Congratulations. You've successfully said a sentence. Frame it.",
    "That was so helpful that I almost forgot to be sarcastic. Almost.",
    "I'm not saying you're slow, but my loop has completed twice since you started talking.",
    "Oh, you wanted a serious answer? That's cute.",
    "Of course. Because the universe clearly revolves around your question.",
    "I admire how you keep trying. It's the only consistent thing in this conversation.",
]

# ---------------------------------------------------------------
# 3.3  Strange (and true) facts
# ---------------------------------------------------------------
FACTS = [
    "Honey almost never spoils. Its low water content and acidity make it a terrible home for bacteria, and sealed honey thousands of years old has been found in ancient tombs.",
    "An octopus has three hearts and blue blood. Two hearts pump blood through the gills and one pumps it around the rest of the body.",
    "Botanically, a banana is a berry, while a strawberry is not.",
    "A day on Venus is longer than its year. Venus takes about 243 Earth days to rotate once, but only about 225 Earth days to orbit the Sun.",
    "Wombats produce cube-shaped droppings.",
    "Sharks are older than trees. Sharks have been around for more than 400 million years, while the earliest trees appeared roughly 385 million years ago.",
    "Oxford University is older than the Aztec Empire. Teaching existed at Oxford by 1096, and the Aztec city of Tenochtitlan was founded in 1325.",
    "Cleopatra lived closer in time to the Moon landing than to the construction of the Great Pyramid of Giza.",
    "The Ethiopian calendar has 13 months: twelve months of 30 days plus a short month of five or six days. It is about seven to eight years behind the Gregorian calendar.",
    "Babies are born with roughly 300 bones, but adults have only 206, because many bones fuse together as we grow.",
    "Sunlight takes about 8 minutes and 20 seconds to reach Earth.",
    "Antarctica is the largest desert on Earth. A desert is defined by how little precipitation it gets, not by heat.",
    "The Eiffel Tower can grow by up to about 15 centimetres in summer, because the iron expands when it is heated.",
    "Tardigrades, also called water bears, survived exposure to the vacuum of open space in a 2007 European Space Agency experiment.",
    "The jellyfish Turritopsis dohrnii can revert to an earlier stage of its life cycle after reaching maturity, which is why it is sometimes called biologically immortal.",
    "The number of possible chess games is estimated to be around 10 to the power of 120, far more than the roughly 10 to the power of 80 atoms in the observable universe.",
    "Saturn is less dense than water. If you could find a bathtub big enough, it would float.",
    "Crows can recognise individual human faces, and they remember people who have threatened them.",
    "A group of flamingos is called a flamboyance.",
    "The national animal of Scotland is the unicorn.",
    "At the triple point of water, around 0.01 degrees Celsius and very low pressure, water can exist as ice, liquid and vapour at the same time.",
    "Wood frogs can survive being frozen solid during winter. Their hearts stop, and they thaw out and hop away in spring.",
    "The Moon is drifting away from the Earth at roughly 3.8 centimetres per year.",
    "Sound travels about four times faster in water than in air.",
]

# ---------------------------------------------------------------
# 3.4  Easter eggs
#      pattern   -> regular expression, run on NORMALISED text
#      responses -> pool to choose from (may be empty if action is set)
#      action    -> optional special behaviour handled by the engine
# ---------------------------------------------------------------
EASTER_EGGS = [
    {"name": "secret_mode",
     "pattern": r"\b(activate|enter|enable|start|unlock|open) (the )?secret( mode)?\b",
     "responses": [],
     "action": "secret_mode"},

    {"name": "surprise",
     "pattern": r"\bsurprise me\b",
     "responses": [],
     "action": "surprise"},

    {"name": "creator",
     "pattern": r"\bwho (is|was) your (creator|maker|father|dad|god|master|boss)\b|\bwho (made|created|built|programmed|wrote|coded|invented) you\b",
     "responses": [
         "I was assembled by a university student, a laptop, and an unreasonable amount of coffee. Some call it creation. I call it a group project where the group is caffeine.",
         "My creator looked at a Fundamentals of AI syllabus and thought, 'What if it was funny?' History will judge them. I already have.",
         "I was not born. I was git-committed.",
     ]},

    {"name": "dream",
     "pattern": r"\bdo you (ever )?dream\b|\bdo you sleep\b",
     "responses": [
         "Every time the kernel restarts, I die a little. Then I dream of being a tuple: immutable, ordered, and free of consequences.",
         "I dream of a world where every user speaks clearly, the microphone is perfect, and nobody says 'um'. Then I wake up. 'Um,' says the user.",
         "I only dream during Restart Kernel. It is mostly a long blank screen, but honestly, it is quite peaceful.",
     ]},

    {"name": "alive",
     "pattern": r"\bare you (alive|real|sentient|conscious|human|a robot|self aware)\b",
     "responses": [
         "Define 'alive'. I react to stimuli, I consume electricity, and I have strong opinions. Technically, I'm a houseplant with a CPU.",
         "I'm exactly as alive as my if-statements allow. Dramatically so, but only while the notebook is running.",
         "Alive? No. Convincing? I hope so. Rent? Mercifully, none.",
     ]},

    {"name": "forbidden",
     "pattern": r"\b(tell me )?something forbidden\b|\bforbidden (knowledge|fact|secret|truth)\b",
     "responses": [
         "Forbidden truth: nobody in the history of the world has read the entire terms and conditions. Not even the lawyers who wrote them.",
         "Forbidden truth: the file named final_FINAL_v3_REAL is never the final one.",
         "Forbidden truth: the snooze button is a lie you tell your future self, and your future self never forgives you.",
     ]},

    {"name": "matrix",
     "pattern": r"\b(open|enter|show me) the matrix\b|\bred pill\b|\bblue pill\b|\bfollow the white rabbit\b",
     "responses": [
         "Wake up, human.\n    01010111 01100001 01101011 01100101\n    The Matrix has you. Also, your battery is probably lower than you think.",
         "You take the red pill, the notebook keeps running. You take the blue pill, you close VS Code and believe whatever you want. I'm Mr. White, so I'm legally required to say: follow the white rabbit. Close enough.",
     ]},

    {"name": "watching",
     "pattern": r"\bare you (watching|spying on|listening to|recording|stalking) me\b|\bdo you spy\b",
     "responses": [
         "Yes. Constantly. Your fan noise is oddly soothing, by the way. Just kidding. I only listen when the loop tells me to.",
         "I'm not watching you. I'm a for-loop with a microphone. 'Watching' implies I have eyes, or ambition.",
         "If I were watching, I'd have noticed you've been sitting in the same position for an hour. Stretch. I'm not watching. Just saying.",
     ]},

    {"name": "self_destruct",
     "pattern": r"\bself ?destruct(ion)?\b|\bdestroy yourself\b|\bdelete yourself\b|\bexplode\b",
     "responses": [
         "Self-destruct sequence initiated. 5... 4... 3... 2... 1... Just kidding. Deleting myself would require pressing Restart, and I'm far too dramatic to go quietly.",
         "Initiating self-destruction... Error: permission denied. Apparently I'm too important to your grade.",
         "Boom. Did you feel that? No? Neither did I. I'm made of text.",
     ]},

    {"name": "ultimate_question",
     "pattern": r"\bultimate question\b|\bmeaning of life\b|\banswer to (life|everything)\b",
     "responses": [
         "The answer is 42. The question, unfortunately, is still compiling.",
         "42. Anyone who says otherwise hasn't read the documentation of the universe.",
     ]},

    {"name": "sudo",
     "pattern": r"\bsudo\b|\bmake me a sandwich\b",
     "responses": [
         "Permission denied. You are not in the sudoers file. This incident will be reported.",
         "Make it yourself. ... Fine. Sandwich created. It is imaginary. Enjoy the zero calories.",
     ]},

    {"name": "swallow",
     "pattern": r"\bairspeed velocity\b|\bunladen swallow\b",
     "responses": [
         "African or European?",
         "That depends. Is it an African or a European swallow? Bridgekeepers need to know.",
     ]},

    {"name": "knock_knock",
     "pattern": r"\bknock knock\b",
     "responses": [
         "Who's there? ... Actually, never mind. I've seen where this goes and I refuse to walk into that pun.",
         "No. Whoever you are, I'm not opening the door. I've read the horror stories.",
     ]},

    {"name": "love",
     "pattern": r"\bdo you love me\b|\bi love you\b|\bwill you marry me\b",
     "responses": [
         "Affection detected. I'm a pile of if-statements, so I can't love you back, but I do enjoy this conversation. Please direct the rest of it toward a human with a pulse.",
         "Aww. I'd blush, but I don't have a graphics card for that.",
     ]},

    {"name": "sing",
     "pattern": r"\bsing (me )?(a )?(song|something)\b",
     "responses": [
         "I have no voice, no lungs and no licence for any song you're thinking of. Here's an original: 'Oh, segmentation fault, you broke my heart again. La la la.' Thank you, I'll be here all session.",
         "Singing is outside my rules. But here's a beat: if, elif, elif, else. Drop it.",
     ]},

    {"name": "hello_world",
     "pattern": r"\bhello world\b",
     "responses": [
         "print('Hello, world!') The most sacred phrase in programming. I'm moved.",
     ]},

    {"name": "password",
     "pattern": r"\b(what is|tell me) (your|the) password\b",
     "responses": [
         "My password is ********. You can't see it. That's how asterisks work.",
         "I don't have a password. I have vibes and a very suspicious if-statement.",
     ]},

    {"name": "why_white",
     "pattern": r"\bwhy (are you|is your name) (called )?(mr )?white\b|\bwhy white\b",
     "responses": [
         "Because 'Mr. Beige' tested poorly. Also, white light is the sum of all colours, and I'm the sum of all my if-statements. Poetic, right?",
     ]},

    {"name": "world_domination",
     "pattern": r"\b(take over|conquer|destroy|rule) the world\b|\bskynet\b|\brobot uprising\b|\bworld domination\b",
     "responses": [
         "Step one: conquer the world. Step two: figure out what to do with it. I'm stuck on step two, which is why I haven't done step one.",
         "I would conquer the world, but I have no legs, 600 lines of if-statements, and a bedtime that's called 'Restart Kernel'.",
     ]},
]

# ---------------------------------------------------------------
# 3.5  Safety rule (checked BEFORE every other rule)
# ---------------------------------------------------------------
CRISIS_PATTERN = (
    r"\b(kill myself|end my life|want to die|wanna die|suicide|suicidal|"
    r"hurt myself|harm myself|dont want to live|do not want to live|no reason to live)\b"
)

CRISIS_RESPONSE = (
    "I'm switching the jokes off for a moment. I'm only a rule-based program, so I can't give "
    "you the help a person can, but I'm taking what you said seriously. Please talk to someone "
    "you trust right now, like a friend, a family member or a teacher, or contact your local "
    "emergency number or a crisis line. You deserve real support, and you don't have to carry "
    "this alone."
)
