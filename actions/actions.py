"""Custom actions for How I Met Your Association.

Each action implements one or more boxes of our conversation flow diagram
(Sub-assignment 5). The diagram box is named in the docstring, so the code
can be checked against the diagram. All association facts come from
knowledge/associations.json and knowledge/docs/ (see knowledge.py); the
fixed texts from the diagram are in content.py.
"""

import os
from typing import Any, Dict, List, Optional, Text

from rasa_sdk import Action, Tracker
from rasa_sdk.events import EventType, SlotSet
from rasa_sdk.executor import CollectingDispatcher

from . import content as c
from . import knowledge as kb

PAGE_SIZE = 3


def _slot(tracker: Tracker, name: str) -> Optional[str]:
    value = tracker.get_slot(name)
    if isinstance(value, str):
        value = value.strip()
    return value or None


def _or_list(names: List[str]) -> str:
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " or " + names[-1]


def _bullets(associations: List[Dict]) -> str:
    return "\n".join(f"• **{a['name']}**: {a['summary']}" for a in associations)


def _known(a: Dict, field: str) -> Optional[str]:
    value = a.get(field)
    return value if kb.is_known(value) else None


def _source_note(a: Dict) -> str:
    """'(from their website, checked 1 December 2026)' when we know it."""
    checked = _known(a, "date_checked")
    return f" (from their website, checked {checked})" if checked else ""


def _contact(a: Optional[Dict]) -> Optional[str]:
    if not a:
        return None
    return _known(a, "contact") or _known(a, "website")


def _not_found_text(name: str, suggestions: List[Dict]) -> str:
    if suggestions:
        return f"I don't have \"{name}\" in my list. Did you mean {_or_list([s['name'] for s in suggestions])}?"
    some = [a["name"] for a in kb.load_associations()[:3]]
    return f"I don't have \"{name}\" in my list. Some that I do know: {_or_list(some)}."


ORDINALS = {"first": 0, "1st": 0, "1": 0, "second": 1, "2nd": 1, "2": 1,
            "third": 2, "3rd": 2, "3": 2, "last": -1}


def _from_list_reference(tracker: Tracker, text: str) -> str:
    """'the first one' -> the first name in the list the bot just showed."""
    names = tracker.get_slot("result_names") or []
    words = kb.normalize(text).split()
    if names and len(words) <= 8 and ("one" in words or len(words) <= 3):
        for w in words:
            if w in ORDINALS:
                i = ORDINALS[w]
                if -len(names) <= i < len(names):
                    return names[i]
    return text


def _current_association(tracker: Tracker) -> Optional[Dict]:
    for slot in ("association_name", "last_association"):
        match, _ = kb.resolve_name(_slot(tracker, slot))
        if match:
            return match
    return None


# ======================================================================
# Stage 1: Orientation  (flow: ask_orientation)
# ======================================================================

class ActionCheckOrientationRequest(Action):
    """Start of Stage 1: is this really a question about the kinds of
    associations, or does the student want to find one ("I want to join an
    association but I don't know where to start")?"""

    def name(self) -> Text:
        return "action_check_orientation_request"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        t = " " + kb.normalize(tracker.latest_message.get("text") or "") + " "
        asks_kinds = any(w in t for w in [" kind ", " kinds ", " type ", " types ", " what is ",
                                          " whats ", " what s ", " explain ", " difference "])
        wants_one = any(w in t for w in [" join ", " find ", " recommend ", " looking for ",
                                         " where to start ", " suggest ", " help me "])
        return [SlotSet("wants_matches_now", bool(wants_one and not asks_kinds))]


class ActionExplainAssociationType(Action):
    """Diagram: <association_type> -> "<explanation of association_type>." """

    def name(self) -> Text:
        return "action_explain_association_type"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        # Repair: interests instead of a kind ("I like tennis and photography")
        said = tracker.latest_message.get("text") or ""
        type_words = set().union(*(i["words"] for i in c.ASSOCIATION_TYPES.values())) | set(c.ASSOCIATION_TYPES)
        hobby_words = [w for w in kb.normalize(said).split()
                       if w not in kb.STOPWORDS and w not in type_words and w not in c.DIRECTION_WORDS]
        if hobby_words and kb.find_by_interests(" ".join(hobby_words), limit=3, use_category_hints=False):
            return [SlotSet("wants_matches_now", True),
                    SlotSet("association_type_found", False),
                    SlotSet("category_input", said)]

        key = c.detect_association_type(_slot(tracker, "association_type"))
        if not key:
            # Repair: unknown kind. The flow asks the menu question again.
            dispatcher.utter_message(text="Hmm, that's not one of the kinds I know.")
            return [SlotSet("association_type_found", False)]

        info = c.ASSOCIATION_TYPES[key]
        examples = [a["name"] for a in kb.in_category(info["category"])][:3]
        text = info["explanation"]
        if examples:
            text += f" In my list: {_or_list(examples)}."
        dispatcher.utter_message(text=text)
        return [SlotSet("association_type_found", True), SlotSet("wants_matches_now", False),
                SlotSet("category", info["category"])]


# ======================================================================
# Stage 2: Fit  (flow: find_association)
# ======================================================================

class ActionResolveCategory(Action):
    """Diagram: <user input> -> <category>, "Clear answer?" and "Which category?".

    Sets category_clear (False -> the flow asks "No worries! Do you like
    something active, something social, or something more relaxed?").
    If the answer already names something specific ("I used to play
    football"), sport_type / study_program is filled so the bot doesn't ask
    "Which sport?" for information the student already gave.
    """

    def name(self) -> Text:
        return "action_resolve_category"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        text = _slot(tracker, "category_input") or ""
        previous = _slot(tracker, "category")
        if tracker.get_slot("follow_up") and previous:
            # Answer to "Which sport?" / "Which programme?": keep the category
            key = "sport_type" if previous == "sports" else "study_program"
            return [SlotSet("follow_up", False), SlotSet("category_clear", True),
                    SlotSet(key, text or "something")]
        if kb.is_vague(text):
            return [SlotSet("category_clear", False)]

        specific = kb.find_by_interests(text, limit=PAGE_SIZE, use_category_hints=False)
        category = kb.detect_category(text)
        if not category:
            words = set(kb.normalize(text).split())
            for cat, hints in c.ACTIVE_SOCIAL_RELAXED.items():
                if words & hints:
                    category = cat
                    break
        if not category and specific:
            category = specific[0].get("category")
        if not category:
            # e.g. "underwater basket weaving": a clear hobby we can't place.
            # Treat it as specific so the flow searches and then offers the
            # closest kind (diagram: "I unfortunately couldn't find that").
            return [SlotSet("category_clear", True), SlotSet("category", None),
                    SlotSet("category_label", None), SlotSet("sport_type", None),
                    SlotSet("study_program", None), SlotSet("follow_up", False),
                    SlotSet("closest_only", None)]

        events: List[EventType] = [
            SlotSet("category_clear", True),
            SlotSet("category", category),
            SlotSet("category_label", c.CATEGORY_LABELS.get(category, category)),
            # a new or corrected answer replaces earlier follow-up answers
            SlotSet("sport_type", None),
            SlotSet("study_program", None),
            SlotSet("follow_up", False),
            SlotSet("closest_only", None),
        ]
        generic = set(kb.content_words(text)) <= c.DIRECTION_WORDS
        if not generic:
            # Something specific was said: skip "Which sport?" / "Which programme?"
            if category == "sports":
                events.append(SlotSet("sport_type", text))
            elif category == "study":
                events.append(SlotSet("study_program", text))
        return events


class ActionFindAssociations(Action):
    """Diagram: "Found in association list?" -> "Here are a few to start with:
    <associations_list>." or "I unfortunately couldn't find that."
    """

    def name(self) -> Text:
        return "action_find_associations"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        category = _slot(tracker, "category")
        closest_only = bool(tracker.get_slot("closest_only"))
        # The full message is included, because the LLM sometimes passes on
        # only part of it ("tennis" from "I like tennis and photography").
        latest = (tracker.latest_message.get("text") or "").strip()
        if latest.startswith("/"):
            latest = ""
        query = " ".join(
            filter(None, [_slot(tracker, "category_input"), _slot(tracker, "sport_type"),
                          _slot(tracker, "study_program"), latest])
        )
        specific = bool(_slot(tracker, "sport_type") or _slot(tracker, "study_program"))
        closest_available = bool(category and kb.in_category(category))

        if closest_only:
            results = kb.in_category(category) if category else []
        else:
            results = kb.find_by_interests(query, limit=50, use_category_hints=False)
            if not results and category and not specific:
                # Only a direction was given ("something social"): show that kind
                results = kb.in_category(category)

        if not results:
            if category and not closest_available:
                dispatcher.utter_message(
                    text=f"I don't have any {c.CATEGORY_LABELS.get(category, '')} associations in my list yet.")
            elif not category:
                dispatcher.utter_message(text="I unfortunately couldn't find that in my list.")
            # Otherwise the flow asks: "I unfortunately couldn't find that.
            # The closest kind is <category>. Want to see those, or pick another kind?"
            return [SlotSet("matches_found", False),
                    SlotSet("closest_available", closest_available)]

        names = [a["name"] for a in results]
        dispatcher.utter_message(text="Here are a few to start with:\n" + _bullets(results[:PAGE_SIZE]))
        events: List[EventType] = [
            SlotSet("matches_found", True),
            SlotSet("result_names", names),
            SlotSet("page", 1.0),
            # "Want to know more about one, compare them, or see more?" follows,
            # so pattern_completed must not add "Is there anything else?"
            SlotSet("skip_completed", True),
            SlotSet("result_category", category),  # kept for "see more"
        ]
        if len(results) == 1:
            events.append(SlotSet("last_association", results[0]["name"]))
        return events


class ActionShowMoreAssociations(Action):
    """Diagram: "What next?" -> "see more" (back to the list)."""

    def name(self) -> Text:
        return "action_show_more_associations"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        names = tracker.get_slot("result_names") or []
        page = int(tracker.get_slot("page") or 1)
        shown = names[page * PAGE_SIZE:(page + 1) * PAGE_SIZE]
        extra = []
        if not shown:
            # Nothing left in this kind: widen to the rest of the category
            category = _slot(tracker, "result_category") or _slot(tracker, "category")
            extra = [a for a in (kb.in_category(category) if category else [])
                     if a["name"] not in names]
            if not extra:
                dispatcher.utter_message(text="That's everything I have for this one.")
                return [SlotSet("skip_completed", True)]
            names = names + [a["name"] for a in extra]
            shown = [a["name"] for a in extra[:PAGE_SIZE]]
        by_name = {a["name"]: a for a in kb.load_associations()}
        dispatcher.utter_message(text="A few more:\n" + _bullets([by_name[n] for n in shown if n in by_name]))
        return [SlotSet("result_names", names), SlotSet("page", float(page + 1)),
                SlotSet("skip_completed", True)]


class ActionAssociationDetails(Action):
    """Diagram: "<association_name> organises <activities>. Contact: <contact>.
    How to join: <steps> (I can't register you myself). Unknown info is marked."
    """

    def name(self) -> Text:
        return "action_association_details"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        wanted = _from_list_reference(tracker, _slot(tracker, "association_name") or "")
        match, suggestions = kb.resolve_name(wanted)
        if not match:
            # Repair: unknown or misspelled name -> suggestions, flow asks again
            dispatcher.utter_message(text=_not_found_text(wanted, suggestions))
            return [SlotSet("association_found", False)]

        lines = []
        if kb.normalize(wanted) not in kb.normalize(match["name"]):
            lines.append(f"I'm guessing you mean **{match['name']}**.")
        lines.append(f"**{match['name']}**: {match['summary']}")
        for field in ["vibe", "language", "cost", "meets"]:
            lines.append(f"{kb.FIELD_LABELS[field]}: {_known(match, field) or '(unknown)'}")
        lines.append(f"How to join: {_known(match, 'how_to_join') or '(unknown)'} (I can't register you myself)")
        lines.append(f"Contact: {_contact(match) or '(unknown)'}")
        if any(not _known(match, f) for f in ["vibe", "language", "cost", "meets", "how_to_join"]):
            lines.append("(unknown) means their website doesn't say, so it's best to ask them.")
        checked = _known(match, "date_checked")
        if checked:
            lines.append(f"Source: their website, checked {checked}.")
        dispatcher.utter_message(text="\n".join(lines))
        return [SlotSet("association_found", True),
                SlotSet("association_name", match["name"]),
                SlotSet("last_association", match["name"])]


class ActionPrefillCompare(Action):
    """"compare them" right after a list of two or more: use the first two."""

    def name(self) -> Text:
        return "action_prefill_compare"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        names = tracker.get_slot("result_names") or []
        if len(names) >= 2 and not _slot(tracker, "association_a") and not _slot(tracker, "association_b"):
            t = " " + kb.normalize(tracker.latest_message.get("text") or "") + " "
            if any(w in t for w in [" them ", " these ", " those ", " both ", " the two "]):
                return [SlotSet("association_a", names[0]), SlotSet("association_b", names[1])]
        return []


class ActionCheckComparePair(Action):
    """Repair before comparing: unknown names or the same association twice."""

    def name(self) -> Text:
        return "action_check_compare_pair"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        a_text = _from_list_reference(tracker, _slot(tracker, "association_a") or "")
        b_text = _from_list_reference(tracker, _slot(tracker, "association_b") or "")
        a, a_sugg = kb.resolve_name(a_text)
        b, b_sugg = kb.resolve_name(b_text)
        if not a or not b:
            missing, sugg = (a_text, a_sugg) if not a else (b_text, b_sugg)
            dispatcher.utter_message(text=_not_found_text(missing, sugg))
            return [SlotSet("compare_ready", False)]
        if a["name"] == b["name"]:
            dispatcher.utter_message(text=f"That's {a['name']} twice, so there's nothing to compare.")
            return [SlotSet("compare_ready", False)]
        return [SlotSet("compare_ready", True),
                SlotSet("association_a", a["name"]), SlotSet("association_b", b["name"])]


PRIORITY_FIELDS = {
    "language": "language", "english": "language", "dutch": "language",
    "cost": "cost", "price": "cost", "money": "cost", "fee": "cost", "cheap": "cost",
    "time": "meets", "commitment": "meets", "often": "meets", "busy": "meets",
    "schedule": "meets", "week": "meets",
    "social": "vibe", "vibe": "vibe", "casual": "vibe", "competitive": "vibe",
    "serious": "vibe", "fun": "vibe",
}
COMPARE_FIELDS = [("language", "Language"), ("cost", "Cost"), ("meets", "Time commitment")]


class ActionCompareAssociations(Action):
    """Diagram: "Here's how they compare on language, cost and time commitment
    (with unknown info being noted)." Sample dialogue use case 2 (Sub-assignment 4):
    ask what matters most first, then compare with that first.
    """

    def name(self) -> Text:
        return "action_compare_associations"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        a_text, b_text = _slot(tracker, "association_a") or "", _slot(tracker, "association_b") or ""
        a, a_sugg = kb.resolve_name(a_text)
        b, b_sugg = kb.resolve_name(b_text)
        if not a or not b:
            missing, sugg = (a_text, a_sugg) if not a else (b_text, b_sugg)
            dispatcher.utter_message(text=_not_found_text(missing, sugg))
            return [SlotSet("compare_ready", False)]
        if a["name"] == b["name"]:
            dispatcher.utter_message(text=f"That's {a['name']} twice, so there's nothing to compare.")
            return [SlotSet("compare_ready", False)]

        priority_words = set(kb.normalize(_slot(tracker, "compare_priority") or "").split())
        focus = next((PRIORITY_FIELDS[w] for w in priority_words if w in PRIORITY_FIELDS), None)
        fields = list(COMPARE_FIELDS)
        if focus == "vibe":
            fields.insert(0, ("vibe", "Vibe"))
        elif focus:
            fields.sort(key=lambda f: f[0] != focus)  # put what matters most first

        lines = ["Here's how they compare:"]
        for field, label in fields:
            lines.append(f"**{label}**")
            for x in (a, b):
                lines.append(f"• {x['name']}: {_known(x, field) or '(unknown)'}")
        if any(not _known(x, f) for x in (a, b) for f, _ in fields):
            lines.append("(unknown) means their website doesn't say.")
        dispatcher.utter_message(text="\n".join(lines))
        return [SlotSet("compare_ready", True)]


# ======================================================================
# Stage 3: Doubts  (flow: ask_concern)
# ======================================================================

class ActionCheckConcern(Action):
    """Diagram: <user input> e.g. "Do I need to speak Dutch?" -> <concern_topic>.

    Reads the question the user just asked, so the topic menu is only shown
    when the question isn't clear yet (e.g. "I have a doubt")."""

    def name(self) -> Text:
        return "action_check_concern"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        text = (tracker.latest_message.get("text") or "").strip()
        if text.startswith("/"):  # started by the safety net
            text = _slot(tracker, "concern_topic") or _last_real_user_text(tracker)
        # "?" = a real question; a menu topic ("the language") also counts
        is_question = "?" in text or bool(c.detect_concern(text))
        vague = kb.normalize(text) in {"", "i have a doubt", "i have a question",
                                        "i have a worry", "question", "doubt"}
        if is_question and not vague:
            return [SlotSet("concern_topic", text), SlotSet("concern_clear", True),
                    SlotSet("skip_completed", False)]
        # The menu question is asked next, so pattern_completed must not add
        # "Is there anything else I can help you with?" after it.
        return [SlotSet("concern_topic", None), SlotSet("concern_clear", False),
                SlotSet("skip_completed", True)]


class ActionAnswerConcern(Action):
    """Diagram: "One of the menu topics?" -> "<fixed answer for concern_topic>"
    or "I'm not sure about that. It's best to ask the association directly at
    <contact>." Before giving up, it searches the copied website text of the
    association (knowledge/docs), as decided after the Sub-assignment 5 feedback.
    """

    def name(self) -> Text:
        return "action_answer_concern"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        question = _slot(tracker, "concern_topic") or tracker.latest_message.get("text", "")
        association = kb.find_name_in_text(question) or _current_association(tracker)
        topic = c.detect_concern(question)
        events: List[EventType] = []
        if association:
            events.append(SlotSet("last_association", association["name"]))

        result = kb.answer_question(association, question) if association else {}

        if topic == "what_to_bring" and c.asks_about_specific_thing(question, association):
            topic = None  # "can I bring my dog?" is not the general what-to-bring question
        if topic:
            info = c.CONCERN_TOPICS[topic]
            specific = _known(association, info["field"]) if association else None
            if specific and topic in ("language", "cost"):
                text = (f"At **{association['name']}**: {specific}{_source_note(association)}. "
                        + info["answer"])
            elif result.get("passages"):
                # The association's own text answers it, e.g. what to bring
                quote = " ".join(result["passages"])
                text = (f"Here's what I know about **{association['name']}**"
                        f"{_source_note(association)}:\n\"{quote}\"")
            else:
                text = info["answer"]
            dispatcher.utter_message(text=text)
            return events + [SlotSet("answer_found", True)]

        if association:
            if result.get("field"):
                label = kb.FIELD_LABELS[result["field"]]
                dispatcher.utter_message(
                    text=f"{label} at **{association['name']}**: {result['text']}{_source_note(association)}.")
                return events + [SlotSet("answer_found", True)]
            if result.get("passages"):
                quote = " ".join(result["passages"])
                dispatcher.utter_message(
                    text=f"Here's what I know about **{association['name']}**{_source_note(association)}:\n\"{quote}\"")
                return events + [SlotSet("answer_found", True)]

        contact = _contact(association)
        if association and contact:
            text = f"I'm not sure about that. It's best to ask {association['name']} directly at {contact}."
        elif association:
            text = f"I'm not sure about that. It's best to ask {association['name']} directly."
        else:
            text = "I'm not sure about that. It's best to ask the association directly."
        dispatcher.utter_message(text=text)
        return events + [SlotSet("answer_found", False)]


# ======================================================================
# Stage 4: First contact  (flow: prepare_first_visit)
# ======================================================================

class ActionSetAssociation(Action):
    """Diagram: "That's understandable! Which association did you find?" ->
    <association_name>. Checks the name exists (with typo suggestions)."""

    def name(self) -> Text:
        return "action_set_association"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        wanted = _slot(tracker, "association_name") or ""
        match, suggestions = kb.resolve_name(wanted)
        if not match:
            dispatcher.utter_message(text=_not_found_text(wanted, suggestions))
            return [SlotSet("association_found", False)]
        return [SlotSet("association_found", True),
                SlotSet("last_association", match["name"])]


def _trial_time(a: Dict) -> Optional[str]:
    return _known(a, "meets")


class ActionFirstVisitTip(Action):
    """Diagram: "<tip for worry_type>. <association_name> has a trial on
    <day, time>." (the question "Shall I write a short message so someone
    expects you?" is asked by the flow)."""

    def name(self) -> Text:
        return "action_first_visit_tip"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        worry = c.detect_worry(_slot(tracker, "worry_type")) or "not_knowing"
        tip = c.WORRY_TYPES[worry]["tip"]
        a, _ = kb.resolve_name(_slot(tracker, "last_association"))
        if a and _trial_time(a):
            when = f" **{a['name']}** meets: {_trial_time(a)}{_source_note(a)}."
        elif a:
            contact = _contact(a)
            when = (f" I don't know when **{a['name']}**'s next trial is"
                    + (f", so check {contact}." if contact else ", so check their website."))
        else:
            when = ""
        dispatcher.utter_message(text=f"{tip}.{when}")
        return []


class ActionDraftMessage(Action):
    """Diagram: 'You could send: "Hi! I'm new and would like to join the trial
    on <day>. Is there someone I can look for?"' and, after "Change something?",
    the same draft with <message_addition>."""

    def name(self) -> Text:
        return "action_draft_message"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        draft = _slot(tracker, "draft_message")
        addition = _slot(tracker, "message_addition")
        a, _ = kb.resolve_name(_slot(tracker, "last_association"))

        if not draft:
            hello = f"Hi {a['name']}!" if a else "Hi!"
            when = _trial_time(a) if a else None
            if when:
                draft = (f"{hello} I'm new and would like to join the trial ({when}). "
                         "Is there someone I can look for?")
            else:
                draft = (f"{hello} I'm new and would like to come to a trial. When is the "
                         "next one, and is there someone I can look for?")
        if addition:
            sentence = addition.strip().rstrip(".")
            low = sentence.lower()
            for prefix in ("add that ", "add ", "say that ", "mention that ", "also say "):
                if low.startswith(prefix):
                    sentence = sentence[len(prefix):]
                    break
            sentence = sentence.strip()
            if sentence:
                sentence = sentence[0].upper() + sentence[1:]
                draft = draft.rstrip() + f" {sentence}."

        contact = _contact(a)
        send_to = f"\nYou can send it to {contact}." if contact else ""
        dispatcher.utter_message(text=f"You could send:\n\"{draft}\"{send_to}")
        return [SlotSet("draft_message", draft)]


# ======================================================================
# Safety net: Rasa would have said nothing (app.py sends "/not_understood")
# ======================================================================

def _last_real_user_text(tracker: Tracker) -> str:
    for e in reversed(tracker.events):
        if e.get("event") == "user":
            text = (e.get("text") or "").strip()
            if text and not text.startswith("/"):
                return text
    return ""


class ActionRecoverFromSilence(Action):
    """The LLM filled a slot without starting a stage, so Rasa had nothing to
    say. Read the student's message ourselves and pick the stage it belongs
    to: Compare, Details or Doubts. Otherwise the diagram's fallback asks to
    rephrase."""

    def name(self) -> Text:
        return "action_recover_from_silence"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        text = _last_real_user_text(tracker)
        t = " " + kb.normalize(text) + " "
        names = tracker.get_slot("result_names") or []

        if any(w in t for w in [" compare ", " vs ", " versus ", " difference ", " better "]):
            mentioned = [a["name"] for a in kb.load_associations()
                         if kb.find_name_in_text(text) and a["name"] == kb.find_name_in_text(text)["name"]]
            pair = (mentioned + [n for n in names if n not in mentioned])[:2]
            if len(pair) == 2:
                return [SlotSet("recover_to", "compare"),
                        SlotSet("association_a", pair[0]), SlotSet("association_b", pair[1])]
            return [SlotSet("recover_to", "compare")]

        listed = _from_list_reference(tracker, text)
        if listed != text:
            return [SlotSet("recover_to", "details"), SlotSet("association_name", listed)]

        named = kb.find_name_in_text(text)
        is_question = "?" in text or bool(c.detect_concern(text))
        if is_question and (c.detect_concern(text) or not named):
            return [SlotSet("recover_to", "concern"), SlotSet("concern_topic", text)]
        if named:
            return [SlotSet("recover_to", "details"), SlotSet("association_name", named["name"])]
        if is_question:
            return [SlotSet("recover_to", "concern"), SlotSet("concern_topic", text)]
        return [SlotSet("recover_to", None)]


# ======================================================================
# Fallback: <unrecognized user input> -> ">2 attempts?"
# ======================================================================

class ActionHandleUnrecognized(Action):
    """Diagram: "I didn't quite understand that, can you say it in a different
    way?" and, after more than 2 attempts, "I'm sorry, I can't help with this.
    You can find all associations on the Radboud website." -> Continue?"""

    def name(self) -> Text:
        return "action_handle_unrecognized"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        attempts = int(tracker.get_slot("fallback_count") or 0) + 1
        if attempts > 2:
            dispatcher.utter_message(text=c.GIVE_UP + "\nIs there anything else I can help you with?")
            return [SlotSet("fallback_count", 0.0)]
        dispatcher.utter_message(text=c.REPHRASE)
        return [SlotSet("fallback_count", float(attempts))]


# ======================================================================
# Small talk (not in the diagram)
# ======================================================================

class ActionChitchat(Action):
    """Short in-persona reply to small talk.

    In the middle of a stage the reply has no question of its own, because
    Rasa asks the stage's open question again right after it (otherwise the
    student gets two questions in a row). Outside a stage it ends with a
    question that steers back to associations."""

    def name(self) -> Text:
        return "action_chitchat"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker,
            domain: Dict[Text, Any]) -> List[EventType]:
        in_stage = any(frame.get("type") == "flow" for frame in (tracker.stack or []))
        if os.environ.get("HIMYA_DEBUG_STACK"):
            print("STACK", [(f.get("type"), f.get("flow_id")) for f in tracker.stack or []])
        dispatcher.utter_message(
            response="utter_chitchat_in_stage" if in_stage else "utter_free_chitchat_response")
        return []
