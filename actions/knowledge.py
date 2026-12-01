"""Knowledge layer for How I Met Your Association.

Loads the association data from knowledge/associations.json and the website
texts from knowledge/docs/<slug>.txt, and provides the three lookups the
custom actions need:

- find_by_interests: match what a student is into to associations
- resolve_name: turn a (possibly misspelled) name into an association
- answer_question: find the passage that answers a question about one
  association, from its structured fields or its website text

Everything here is plain Python with no LLM, so answers always come from the
data and never get invented.
"""

import difflib
import json
import re
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# HIMYA_KNOWLEDGE_DIR lets tests use a separate data set
KNOWLEDGE_DIR = Path(os.environ.get("HIMYA_KNOWLEDGE_DIR")
                     or Path(__file__).resolve().parent.parent / "knowledge")
DATA_FILE = KNOWLEDGE_DIR / "associations.json"
DOCS_DIR = KNOWLEDGE_DIR / "docs"

UNKNOWN = "unknown"

CATEGORIES = ["sports", "creative", "social", "study", "international"]

# Words a student might use, mapped to words we store as interests/categories.
SYNONYMS = {
    "soccer": "football",
    "footy": "football",
    "sport": "sports",
    "sporty": "sports",
    "workout": "sports",
    "gym": "fitness",
    "running": "athletics",
    "run": "athletics",
    "track": "athletics",
    "photo": "photography",
    "photos": "photography",
    "camera": "photography",
    "pictures": "photography",
    "singing": "choir",
    "sing": "choir",
    "band": "music",
    "instrument": "music",
    "acting": "theatre",
    "theater": "theatre",
    "drama": "theatre",
    "painting": "art",
    "drawing": "art",
    "arts": "art",
    "games": "gaming",
    "boardgames": "board games",
    "party": "social",
    "parties": "social",
    "friends": "social",
    "people": "social",
    "drinks": "social",
    "internationals": "international",
    "abroad": "international",
    "culture": "creative",
    "cultural": "creative",
    "music": "music",
    "studies": "study",
    "programme": "study",
    "program": "study",
}

# Category hints: words that point to a whole category.
CATEGORY_HINTS = {
    "sports": {"sports", "sport", "fitness", "team", "outdoor", "active",
               "football", "soccer", "futsal", "rugby", "hockey", "tennis",
               "basketball", "volleyball", "handball", "korfball", "badminton",
               "squash", "running", "athletics", "rowing", "sailing", "swimming",
               "cycling", "climbing", "golf", "boxing", "judo", "fencing",
               "skating", "gym", "frisbee", "cricket", "baseball", "gymnastics",
               "gymnastic", "turnen"},
    "creative": {"creative", "music", "art", "theatre", "photography", "choir",
                 "dance", "film", "writing", "culture", "cultural", "relaxed",
                 "singing", "guitar", "piano", "band", "orchestra", "painting",
                 "drawing", "acting", "poetry", "reading", "books", "games"},
    "social": {"social", "party", "parties", "drinks", "fun", "dinner", "dinners"},
    "study": {"study", "studies", "faculty", "course", "programme", "program",
              "career", "classmates", "master", "masters", "bachelor", "msc", "bsc"},
    "international": {"international", "internationals", "abroad", "exchange",
                      "erasmus", "english"},
}

STOPWORDS = {
    "i", "im", "me", "my", "a", "an", "the", "and", "or", "but", "to", "of",
    "in", "on", "at", "for", "with", "is", "it", "its", "are", "be", "do",
    "does", "did", "can", "could", "would", "will", "you", "your", "they",
    "them", "their", "there", "this", "that", "what", "which", "who", "how",
    "about", "like", "love", "enjoy", "into", "really", "also", "some",
    "something", "stuff", "things", "thing", "want", "wanna", "would", "lot",
    "lots", "much", "very", "so", "too", "just", "maybe", "kind", "sort",
    "play", "playing", "doing", "do", "have", "has", "had", "any", "anything",
    "association", "associations", "club", "clubs", "student", "students",
    "join", "find", "looking", "look", "something", "on", "side", "hobby",
    "hobbies", "free", "time", "spare", "bit", "little", "know", "dont",
    "not", "no", "yes", "if", "be", "been", "get", "go", "going", "as",
    "from", "by", "we", "us", "our", "he", "she", "him", "her", "was", "were",
}

VAGUE_PHRASES = [
    "don't know", "dont know", "no idea", "not sure", "anything", "whatever",
    "no clue", "idk", "dunno", "surprise me", "everything", "nothing really",
    "meet new people", "meet people", "new people", "make friends",
    "join an association", "find an association", "find one",
]

# Question words mapped to the structured field that answers them.
FIELD_KEYWORDS = {
    "cost": {"cost", "costs", "price", "fee", "fees", "pay", "money",
             "expensive", "cheap", "contribution", "membership", "euro", "euros"},
    "language": {"language", "english", "dutch", "speak", "speaking",
                 "international", "internationals"},
    "how_to_join": {"join", "sign", "signup", "register", "become", "member",
                    "apply", "trial", "start"},
    "meets": {"when", "meet", "meeting", "train", "training", "trainings", "practice",
              "schedule", "often", "week", "weekly", "day", "days", "time"},
    "contact": {"contact", "email", "mail", "instagram", "reach", "message",
                "phone"},
    "vibe": {"vibe", "atmosphere", "social", "friendly", "welcoming",
             "competitive", "casual", "serious", "beginner", "beginners",
             "drinking", "party", "fun"},
}

# Words too common to show that a sentence answers the question
GENERIC_WORDS_RAW = [
    "team", "teams", "club", "clubs", "association", "associations", "student",
    "students", "member", "members", "they", "have", "do", "does", "is", "are",
    "can", "need", "there", "any", "also", "new", "people", "nijmegen", "radboud",
]

# Multi-word phrases that clearly point at one field.
FIELD_PHRASES = {
    "cost": ["how much", "is it free", "for free"],
    "language": ["speak english", "in english", "only dutch"],
    "how_to_join": ["sign up", "how do i join", "how can i join"],
    "meets": ["how often", "what time", "which day"],
}

FIELD_LABELS = {
    "cost": "Cost",
    "language": "Language",
    "how_to_join": "How to join",
    "meets": "When they meet",
    "contact": "Contact",
    "vibe": "Vibe",
}


# ---------------------------------------------------------------- loading

_cache: Dict[str, object] = {}


def load_associations() -> List[Dict]:
    """Load associations, reloading when the file changes."""
    mtime = DATA_FILE.stat().st_mtime if DATA_FILE.exists() else 0
    if _cache.get("mtime") != mtime:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8")) if mtime else []
        for item in data:
            item.setdefault("slug", slugify(item["name"]))
            item.setdefault("interests", [])
        _cache["mtime"] = mtime
        _cache["data"] = data
    return _cache["data"]  # type: ignore[return-value]


def load_doc(slug: str) -> str:
    path = DOCS_DIR / f"{slug}.txt"
    return path.read_text(encoding="utf-8") if path.exists() else ""


# ---------------------------------------------------------------- text helpers

def slugify(text: str) -> str:
    text = text.lower().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def normalize(text: str) -> str:
    text = (text or "").lower().replace("’", "'").replace("'", "")
    return re.sub(r"[^a-z0-9& ]+", " ", text).strip()


def stem(word: str) -> str:
    for suffix in ("ing", "ers", "es", "s"):
        if len(word) > 4 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def content_words(text: str) -> List[str]:
    words = []
    for w in normalize(text).split():
        if w in STOPWORDS or len(w) < 2:
            continue
        words.append(SYNONYMS.get(w, w))
    return words


def is_known(value: Optional[str]) -> bool:
    return bool(value) and normalize(str(value)) not in {"unknown", "", "n a", "na"}


def is_vague(text: str) -> bool:
    t = normalize(text)
    if not t:
        return True
    if any(p.replace("'", "") in t for p in VAGUE_PHRASES):
        # vague only if nothing else (like a hobby) was said
        goal_words = {"idea", "sure", "clue", "meet", "new", "people", "make", "friends",
                      "join", "association", "associations", "find", "one", "want",
                      "start", "know", "where", "really"}
        raw = [w for w in t.split() if w not in STOPWORDS]
        return not raw or all(w in goal_words for w in raw)
    return False


# Checked in this order: "people from my study" is study, not social
CATEGORY_ORDER = ["study", "international", "sports", "creative", "social"]


def detect_category(text: str) -> Optional[str]:
    words = set(content_words(text))
    for cat in CATEGORY_ORDER:
        hints = CATEGORY_HINTS[cat]
        if cat in words or words & hints:
            return cat
    return None


# ---------------------------------------------------------------- matching

def find_by_interests(text: str, limit: int = 3, use_category_hints: bool = True) -> List[Dict]:
    """Return the associations that best match what the student is into.

    With use_category_hints=False only real keyword/name matches count, so
    "sports" alone matches nothing but "football" matches FC Kunde.
    """
    words = content_words(text)
    if not words:
        return []
    scored: List[Tuple[float, Dict]] = []
    for a in load_associations():
        keywords = {stem(normalize(k)) for k in a.get("interests", [])}
        keyword_words = set()
        for k in a.get("interests", []):
            keyword_words.update(stem(w) for w in normalize(k).split())
        name_words = {stem(w) for w in normalize(a["name"]).split()}
        score = 0.0
        for w in words:
            sw = stem(w)
            if sw in keywords or sw in keyword_words:
                score += 3
            elif sw in name_words:
                score += 2
            elif difflib.get_close_matches(sw, list(keyword_words), n=1, cutoff=0.85):
                score += 2  # small typo, e.g. "footbal"
            if use_category_hints and (
                w == a.get("category") or w in CATEGORY_HINTS.get(a.get("category", ""), set())
            ):
                score += 1
        if score > 0:
            scored.append((score, a))
    scored.sort(key=lambda x: (-x[0], x[1]["name"]))
    return [a for _, a in scored[:limit]]


def in_category(category: str) -> List[Dict]:
    return [a for a in load_associations() if a.get("category") == category]


def resolve_name(text: Optional[str]) -> Tuple[Optional[Dict], List[Dict]]:
    """Return (match, suggestions). match is None if we are not confident."""
    if not text:
        return None, []
    query = normalize(text)
    associations = load_associations()
    # 1. exact or contained name
    for a in associations:
        name = normalize(a["name"])
        if query == name or (len(query) >= 4 and (query in name or name in query)):
            return a, []
    # 2. fuzzy name match (typos like "fc kundee")
    scored = []
    for a in associations:
        name = normalize(a["name"])
        ratio = difflib.SequenceMatcher(None, query, name).ratio()
        token_hit = max(
            (difflib.SequenceMatcher(None, q, n).ratio()
             for q in query.split() for n in name.split() if len(n) > 2),
            default=0,
        )
        scored.append((max(ratio, token_hit * 0.9), a))
    scored.sort(key=lambda x: -x[0])
    if scored and scored[0][0] >= 0.8:
        return scored[0][1], []
    suggestions = [a for score, a in scored if score >= 0.5][:3]
    return None, suggestions


NAME_GENERIC = {"study", "association", "student", "students", "nijmegen", "club", "dance", "fever"}


def find_name_in_text(text: Optional[str]) -> Optional[Dict]:
    """Find an association mentioned inside a longer sentence,
    e.g. "Do I need to speak Dutch at FC Kunde?"."""
    t = f" {normalize(text or '')} "
    best = None
    for a in load_associations():
        name = normalize(a["name"])
        short = name[2:].strip() if name.startswith("t ") else name  # "'t Haasje" -> "haasje"
        # distinctive single words of the name: "CognAC" in "SV CognAC"
        name_words = {w for w in name.split() if len(w) >= 4 and w not in NAME_GENERIC}
        for candidate in {name, short} | name_words:
            if len(candidate) >= 4 and f" {candidate} " in t:
                if not best or len(name) > len(normalize(best["name"])):
                    best = a
    return best


# ---------------------------------------------------------------- answering

def _split_sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if len(p.strip()) > 20]


def answer_question(association: Dict, question: str) -> Dict:
    """Find the answer to a question about one association.

    Returns {"field": ..., "text": ...} for a structured answer,
    {"passages": [...]} for website text, or {} if nothing relevant.
    """
    q_words = {stem(w) for w in content_words(question)}
    raw_words = set(normalize(question).split())

    # 1. structured fields (exact facts from the data sheet)
    q_norm = " " + normalize(question) + " "
    best_field, best_hits = None, 0
    for field, keys in FIELD_KEYWORDS.items():
        hits = len(raw_words & keys) + len(q_words & {stem(k) for k in keys})
        hits += 2 * sum(1 for p in FIELD_PHRASES.get(field, []) if f" {p} " in q_norm)
        if hits > best_hits:
            best_field, best_hits = field, hits
    if best_field and is_known(association.get(best_field)):
        field_answer = {"field": best_field, "text": association[best_field]}
    else:
        field_answer = None

    # 2. website text (the "RAG-lite" part: retrieve the best sentences)
    # The website text plus the team's own summary and vibe notes
    doc = " ".join(
        part for part in [load_doc(association.get("slug") or slugify(association["name"])),
                          association.get("summary", ""), association.get("vibe", "")]
        if is_known(part)
    )
    passages: List[Tuple[int, str]] = []
    name_words = {stem(w) for w in normalize(association["name"]).split()}
    generic = {stem(w) for w in GENERIC_WORDS_RAW}
    useful = q_words - generic - name_words
    if doc and useful:
        for sentence in _split_sentences(doc):
            s_words = {stem(w) for w in content_words(sentence)}
            overlap = len(useful & s_words)
            if overlap:
                passages.append((overlap, sentence))
        passages.sort(key=lambda x: -x[0])
    good = [s for score, s in passages if score >= max(1, passages[0][0] - 1)][:2] if passages else []

    if field_answer and best_field != "vibe":
        return field_answer
    if good:
        return {"passages": good}
    if field_answer:
        return field_answer
    return {}


def unknown_fields(association: Dict, fields: List[str]) -> List[str]:
    return [FIELD_LABELS[f].lower() for f in fields if not is_known(association.get(f))]
