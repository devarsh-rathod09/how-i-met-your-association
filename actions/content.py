"""Fixed texts the bot uses, taken from our conversation flow diagram (Sub-assignment 5).

Every text here appears as a box in the diagram. Where the diagram writes
<something> in angle brackets, the actions fill it in from the association
data in knowledge/. Keeping these texts in one place makes it easy to check
them against the diagram.

General statements are deliberately careful: specific facts (costs, days,
language) only ever come from the association data, never from this file.
"""

from typing import Dict, Optional

from . import knowledge as kb


# ------------------------------------------------------------------ Stage 1
# "There are a few main kinds: study associations (...), student associations
# (...), and sports, culture and international associations."
# Diagram slot: <association_type>  ->  "<explanation of association_type>."

ASSOCIATION_TYPES: Dict[str, Dict] = {
    "study": {
        "label": "study associations",
        "words": {"study", "studies", "programme", "program", "faculty", "course"},
        "explanation": (
            "A study association is run by and for students of the same "
            "programme. They organise activities, committees and study trips, "
            "so it's the easiest way to get to know people from your own study."
        ),
        "category": "study",
    },
    "student": {
        "label": "student associations",
        "words": {"student", "general", "social", "dinner", "dinners", "party", "parties"},
        "explanation": (
            "Student associations are also called social clubs: they're about "
            "building a social life next to your studies, with dinners, parties "
            "and friends outside your programme. Some are traditional, some more alternative."
        ),
        "category": "social",
    },
    "sports": {
        "label": "sports associations",
        "words": {"sport", "sports", "team", "active", "fitness"},
        "explanation": (
            "Sports associations are for playing a sport with other students, "
            "from competitive teams to just for fun."
        ),
        "category": "sports",
    },
    "culture": {
        "label": "culture associations",
        "words": {"culture", "cultural", "creative", "music", "art", "theatre",
                  "photography", "dance", "film"},
        "explanation": (
            "Culture associations are for creative things like music, theatre, "
            "photography or dance."
        ),
        "category": "creative",
    },
    "international": {
        "label": "international associations",
        "words": {"international", "internationals", "exchange", "erasmus", "abroad"},
        "explanation": (
            "International associations bring international and Dutch students "
            "together, with events that help you settle in."
        ),
        "category": "international",
    },
}


def detect_association_type(text: Optional[str]) -> Optional[str]:
    words = {kb.stem(w) for w in kb.normalize(text or "").split()}
    for key, info in ASSOCIATION_TYPES.items():
        if key in words or words & {kb.stem(w) for w in info["words"]}:
            return key
    return None


# ------------------------------------------------------------------ Stage 2
# "No worries! Do you like something active, something social, or something
# more relaxed?"  -> answers mapped to a category
ACTIVE_SOCIAL_RELAXED = {
    "sports": {"active", "move", "moving", "exercise", "outside", "outdoor"},
    "social": {"social", "people", "friends", "party", "parties", "drinks"},
    "creative": {"relaxed", "relax", "chill", "calm", "quiet", "slow"},
}

# Words that only give a direction, not a specific hobby. If an answer has
# only these, the bot asks the follow-up ("Which sport?", "Which programme?").
DIRECTION_WORDS = {
    "sport", "sports", "active", "team", "fitness", "outdoor", "outside", "move",
    "social", "people", "friends", "fun", "party", "parties", "creative",
    "culture", "cultural", "relaxed", "relax", "chill", "study", "studies",
    "programme", "program", "international", "internationals", "something",
    "stuff", "things", "kind", "ones", "like", "want", "love", "into", "meet",
    "new", "doing", "play", "playing", "maybe",
}

CATEGORY_LABELS = {
    "sports": "sports",
    "creative": "creative / culture",
    "social": "social",
    "study": "study",
    "international": "international",
}


# ------------------------------------------------------------------ Stage 3
# "Good to check! Is it about language, cost, drinking culture, being the only
# international, or what to bring?"
# Diagram: "<fixed answer for concern_topic>" (e.g. "Internationals are
# welcome, but not every activity is in English. Ask them to be sure")
CONCERN_TOPICS: Dict[str, Dict] = {
    "language": {
        "words": {"language", "dutch", "english", "speak", "speaking"},
        "field": "language",
        "answer": (
            "Internationals are welcome at a lot of associations, but not every "
            "activity is in English. Ask them to be sure."
        ),
    },
    "cost": {
        "words": {"cost", "costs", "price", "fee", "fees", "pay", "money",
                  "expensive", "cheap", "contribution", "free"},
        "field": "cost",
        "answer": (
            "Most associations ask a yearly membership fee, and it differs per "
            "association. Check their website or ask them before you sign up."
        ),
    },
    "drinking": {
        "words": {"drinking", "drink", "drinks", "alcohol", "beer", "borrel",
                  "sober", "party", "parties"},
        "field": "vibe",
        "answer": (
            "Drinks (a \"borrel\") are part of the social side at a lot of "
            "associations, but you don't have to drink alcohol to join in. "
            "Ask them how their socials usually go."
        ),
    },
    "only_international": {
        "words": {"only", "alone", "international", "internationals", "foreigner",
                  "foreign", "outsider", "fit"},
        "field": "language",
        "answer": (
            "You're probably not the only one: many associations have "
            "international members. Ask them how many internationals usually join."
        ),
    },
    "what_to_bring": {
        "words": {"bring", "wear", "clothes", "shoes", "equipment", "gear",
                  "need", "prepare"},
        "field": "how_to_join",
        "answer": (
            "Usually just yourself. For sports, bring sports clothes and shoes. "
            "Ask them if you need anything specific."
        ),
    },
}

BRING_WORDS = {"bring", "wear", "clothes", "shoes", "equipment", "gear", "need",
               "prepare", "anything", "what", "should", "take", "first", "time",
               "training", "trial", "session", "own", "something", "special"}


def asks_about_specific_thing(question: str, association: Optional[Dict]) -> bool:
    """True for "can I bring my dog?": a specific thing, not "what should I bring?"."""
    name_words = set(kb.normalize(association["name"]).split()) if association else set()
    extra = [w for w in kb.normalize(question).split()
             if w not in kb.STOPWORDS and w not in BRING_WORDS and w not in name_words and len(w) > 2]
    return bool(extra)


CONCERN_LABELS = {
    "language": "the language",
    "cost": "the cost",
    "drinking": "the drinking culture",
    "only_international": "being the only international",
    "what_to_bring": "what to bring",
}


def detect_concern(text: Optional[str]) -> Optional[str]:
    t = kb.normalize(text or "")
    words = {kb.stem(w) for w in t.split()}
    # "the only international" must win over plain "international"
    if "only international" in t or "only foreigner" in t or "only one" in t:
        return "only_international"
    best, best_hits = None, 0
    for key, info in CONCERN_TOPICS.items():
        hits = len(words & {kb.stem(w) for w in info["words"]})
        if hits > best_hits:
            best, best_hits = key, hits
    return best


# ------------------------------------------------------------------ Stage 4
# "What feels hardest: arriving alone, starting conversations, or not knowing
# what to expect?"   ->  "<tip for worry_type>."
WORRY_TYPES: Dict[str, Dict] = {
    "arriving_alone": {
        "words": {"alone", "arriving", "arrive", "myself", "nobody", "lonely"},
        "tip": (
            "Arriving alone is really normal, most first-timers do. Tell whoever "
            "is at the door it's your first time, and they'll show you around"
        ),
    },
    "starting_conversations": {
        "words": {"conversation", "conversations", "talk", "talking", "shy",
                  "awkward", "small", "chat"},
        "tip": (
            "An easy opener is asking someone how long they've been a member, "
            "or what they'd recommend for a newbie. People like that question"
        ),
    },
    "not_knowing": {
        "words": {"expect", "know", "unknown", "happen", "happens", "what", "nervous"},
        "tip": (
            "Not knowing what to expect is the scary bit, so ask them before you "
            "go what a first evening looks like"
        ),
    },
}


def detect_worry(text: Optional[str]) -> Optional[str]:
    words = {kb.stem(w) for w in kb.normalize(text or "").split()}
    best, best_hits = None, 0
    for key, info in WORRY_TYPES.items():
        hits = len(words & {kb.stem(w) for w in info["words"]})
        if hits > best_hits:
            best, best_hits = key, hits
    return best


# ---------------------------------------------------------------- fallback
# "<unrecognized user input>" -> ">2 attempts?"
REPHRASE = "I didn't quite understand that, can you say it in a different way?"
GIVE_UP = (
    "I'm sorry, I can't help with this. You can find all associations on the "
    "Radboud website: https://www.ru.nl/en/students/student-life/student-organisations"
)
