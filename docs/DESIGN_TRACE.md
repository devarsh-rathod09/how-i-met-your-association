# Design trace: from our assignments to the implementation

This file shows where each earlier design decision of **How I Met Your Association** is implemented, so the code can be checked against our submitted assignments.

| Sub-assignment | What we decided | Where it is in the repository |
|---|---|---|
| 2: personas, use cases, user stories | Target user: new and international Radboud students. Use cases: find matching associations, look up a specific association, browse associations by category | `find_association` flow (by interest or by category), `association_details` flow (look up by name) |
| 3: persona | Goals **Accurate, Guiding, Flexible**. Tone: casual, excited, expert. Traits: patient, straightforward, eager. Short answers that end in a question, no compliments | All bot texts in `domain.yml` and `actions/content.py`; facts only from `knowledge/` (Accurate) |
| 4: sample dialogues | Three use cases: (1) find by interest, (2) compare, asking a question first, (3) social setting and details | (1) `find_association`, (2) `compare_associations` with `utter_ask_compare_priority`, (3) `ask_concern` and `association_details` |
| 5: conversation flow diagram | Four stages: Orientation, Fit, Doubts, First contact, plus a fallback and "Continue?" | `data/flows.yml` and `data/patterns.yml`. The diagram is in `docs/flowchart.pdf`, and the table below maps every box |
| 5: lecturer feedback | (a) no opening message, (b) answer from unstructured text, (c) double messages | (a) `pattern_session_start` + `utter_welcome`; (b) `knowledge/docs/*.txt` searched by `action_answer_concern`; (c) `pattern_completed` replaced |
| Knowledge-base presentation | Structured data + retrieval over copied website text; when unknown, say so and give the contact | `knowledge/associations.json` + `knowledge/docs/`, used by `actions/knowledge.py` |
| 6: evaluation plan | Rasa test cases: one happy-path and one repair test per flow. Heuristic findings: the greeting doesn't say what the bot can do; misspelled names get no suggestions | `e2e_tests/happy_paths.yml`, `e2e_tests/repair_paths.yml`. Both findings are fixed (`utter_welcome`; typo suggestions in `knowledge.resolve_name`) |
| 7: preliminary implementation | Happy paths and repair paths | See "Repair paths" below |

## Diagram boxes and where they are implemented

The flow ids are the ones written in the diagram. Comments in `data/flows.yml` quote the box each step implements.

### Start, fallback and "Continue?"

| Diagram box | Implementation |
|---|---|
| "Hi! I'm your association guide. How can I help you today?" | `pattern_session_start` → `utter_welcome` (wording changed, see "Deliberate changes") |
| `<unrecognized user input>` → "I didn't quite understand that, can you say it in a different way?" | `pattern_cannot_handle` → `action_handle_unrecognized` |
| ">2 attempts?" → "I'm sorry, I can't help with this. You can find all associations on the Radboud website." | `action_handle_unrecognized` counts attempts in slot `fallback_count` |
| "Continue? Is there anything else I can help you with?" | `pattern_completed` → `utter_anything_else` (runs after every stage) |

### Stage 1: Orientation (`ask_orientation`)

| Diagram box | Implementation |
|---|---|
| "There are a few main kinds: study associations (…), student associations (…), and sports, culture and international associations. Which one would you like to know more about?" | `utter_ask_association_type` (collect `association_type`) |
| `<explanation of association_type>`. "Shall we find one that fits you?" | `action_explain_association_type` (texts in `content.ASSOCIATION_TYPES`), then `utter_ask_wants_to_find` |
| "Wants to find one?" Yes → Stage 2 / No → Continue? | `link: find_association` / `END` |

### Stage 2: Fit (`find_association`, `association_details`, `compare_associations`)

| Diagram box | Implementation |
|---|---|
| "What are you looking for: sports, something social, something creative, people from your study, or other internationals?" | `utter_ask_category_input` (collect `category_input`) |
| "Clear answer?" No/unsure → "No worries! Do you like something active, something social, or something more relaxed?" | `action_resolve_category` sets `category_clear`; `utter_ask_category_input_unclear` |
| "Which category?" Sport → "Nice! Which sport do you like to do or are you interested in?" → `<sport_type>` | step `which_category` → `utter_ask_sport_type`; `action_resolve_category` stores the answer in `sport_type` |
| Study → "Cool! Which programme do you study?" → `<study_program>` | `utter_ask_study_program`; stored in `study_program` |
| social / culture / international → search | step `which_category` → `search` |
| "Found in association list?" | `action_find_associations` sets `matches_found` |
| No → "I unfortunately couldn't find that. The closest kind is `<category>`. Want to see those, or pick another kind?" | `utter_ask_show_closest` (collect `show_closest`) |
| Yes → "Here are a few to start with: `<associations_list>`. Want to know more about one, compare them, or see more?" | `action_find_associations` (list) + `utter_ask_next_step` |
| "What next?" details / compare / see more | The student's reply starts `association_details` ("the second one"), `compare_associations` ("compare them") or `show_more_associations` ("see more"); list references are resolved from the list just shown |
| compare → "Here's how they compare on language, cost and time commitment (with unknown info being noted). Which one appeals to you?" | `compare_associations`: `action_compare_associations` + `utter_ask_which_appeals` |
| details → "`<association_name>` organises `<activities>`. Contact: `<contact>`. How to join: `<steps>` (I can't register you myself). Unknown info is marked. Want help preparing your first visit?" | `association_details`: `action_association_details` + `utter_ask_wants_first_visit_help` |
| "Wants help?" Yes → Stage 4 / No → Continue? | `link: prepare_first_visit` / `END` |

### Stage 3: Doubts (`ask_concern`)

| Diagram box | Implementation |
|---|---|
| `<user input>` e.g. "Do I need to speak Dutch?" → `<concern_topic>` | `action_check_concern` reads the question into `concern_topic` |
| "Good to check! Is it about language, cost, drinking culture, being the only international, or what to bring?" | `utter_concern_menu`, only when the question isn't clear yet; the student's reply (e.g. "the language") is read the same way |
| "One of the menu topics?" Yes → `<fixed answer for concern_topic>` | `action_answer_concern`, fixed answers in `content.CONCERN_TOPICS` |
| No → "I'm not sure about that. It's best to ask the association directly at `<contact>`." | `action_answer_concern` (after first searching the association's own text) |
| "Asked during another stage?" Yes → "Anyway, back to where we were: `<repeat the question of that stage>`" → continues where it was interrupted | `pattern_continue_interrupted` → `utter_flow_continue_interrupted`, then the interrupted question is asked again |
| No → Continue? | `pattern_completed` |

### Stage 4: First contact (`prepare_first_visit`)

| Diagram box | Implementation |
|---|---|
| "Association already known?" | first step checks slot `last_association` |
| No → "That's understandable! Which association did you find?" | `utter_ask_which_association_found` + `action_set_association` |
| "What feels hardest: arriving alone, starting conversations, or not knowing what to expect?" | `utter_ask_worry_type` (collect `worry_type`) |
| "`<tip for worry_type>`. `<association_name>` has a trial on `<day, time>`. Shall I write a short message so someone expects you?" | `action_first_visit_tip` (tips in `content.WORRY_TYPES`) + `utter_ask_wants_message` |
| "You could send: "Hi! I'm new and would like to join the trial on `<day>`. Is there someone I can look for?" Want to change anything?" | `action_draft_message` + `utter_ask_change_message` |
| "Change something?" Yes → `<message_addition>` → new draft | `utter_ask_message_addition` → `action_draft_message` → back to "Want to change anything?" |
| "How do you feel about going now?" "Feels ready?" No → back to "What feels hardest" | `utter_ask_feels_ready`, step `back_to_worry` |
| Yes → "Love that! Good luck, and let me know how it went." → Continue? | `utter_good_luck` → `pattern_completed` |

## Repair paths (Sub-assignment 7)

| Repair situation | What the bot does | Where |
|---|---|---|
| Not understood | "I didn't quite understand that…"; after more than 2 attempts it points to the Radboud website | `action_handle_unrecognized` |
| Vague answer ("I don't know") | Asks "active, social or relaxed?" (diagram) | `find_association` → `ask_unclear` |
| No match | Offers the closest kind, or asks again | `offer_closest`, `no_match` |
| Misspelled name ("Cyclop") | "I'm guessing you mean De Cycloop" | `knowledge.resolve_name` |
| Unknown name ("Tandem") | Says so, suggests known ones, asks again | `retry_name` steps |
| Correction ("actually, I meant photography") | "Got it, I've changed that." and redoes the search | Rasa `pattern_correction` |
| Interruption (a doubt in the middle of another stage) | Answers, then "Anyway, back to where we were:" plus the question again | `pattern_continue_interrupted` |
| Change of mind ("never mind") | "No problem, I've dropped that." | Rasa `pattern_cancel_flow` |
| Repetition ("what did you say?") | Repeats its last message | Rasa `pattern_repeat_bot_messages` |
| Off-topic / small talk | Short in-persona reply. During a stage it has no question of its own and the stage question is asked again; outside a stage it steers back to associations | `pattern_chitchat` → `action_chitchat` |
| Same association twice in a comparison | "That's FC Kunde twice…", asks again | `action_check_compare_pair` |
| Information not in our data | "I'm not sure about that. It's best to ask … at `<contact>`." Never invented | `action_answer_concern` |
| Not ready after the tips | Goes back to "What feels hardest…" (diagram loop) | `prepare_first_visit` → `back_to_worry` |

## Deliberate changes from the diagram, and why

1. **Opening message.** The diagram says "Hi! I'm your association guide. How can I help you today?". After Sub-assignment 4 we decided the bot should be interactive rather than a "guide", and the Sub-assignment 5 feedback said users could not tell what the bot can do. The welcome message now names what it can do and keeps "How can I help you today?".
2. **Compare asks a question first.** Our sample dialogue for use case 2 (Sub-assignment 4) asks what matters most before comparing. The diagram's compare box has no question, so we added it before the comparison.
3. **Doubts use the association's own data first.** If the student has an association in mind and our data or the copied website text answers the question, the bot gives that (with the date the data was checked) before the general answer. This follows the Sub-assignment 5 feedback about unstructured text and our knowledge-base presentation.
4. **Retrieval without Enterprise Search.** Our presentation planned Rasa's Enterprise Search. That needs an embedding model and LLM key which the course's Rasa-hosted model does not provide, so the retrieval over `knowledge/docs/` is a keyword search inside a custom action (`knowledge.answer_question`). It follows the same idea: answer only from the retrieved text, and say so when nothing relevant is found.
5. **Trial day.** We have no reliable trial dates, so the bot gives the "when they meet" field from our data, or says it doesn't know and points to the contact.
6. **Small extra flows** (not in the diagram): greeting, "what can you do?", goodbye, and small talk. They keep the conversation going and support the persona.
7. **Our code reads some answers instead of the LLM.** In testing with the real LLM, it sometimes put an answer in the slot of a later question (e.g. "football" into the sport slot while the bot was still asking the first question), so the bot repeated its question. The answers to "Which sport?"/"Which programme?" and the doubt question are therefore read by our actions (`action_resolve_category`, `action_check_concern`), and the Doubts flow has no slot for the LLM to fill, so the LLM can only start it. For the same reason "What feels hardest?" is always asked instead of being guessed by the LLM, and "Want to know more about one, compare them, or see more?" is asked without waiting in a slot: in testing, the LLM filed a doubt ("how much does De Cycloop cost?") as an answer to it, so the doubt was ignored. Now every reply to the list is read as a new request.
8. **Type explanations** in Stage 1 use Radboud's own descriptions of study associations and student associations (ru.nl, "Become an active student").

## Where the data comes from

- `knowledge/associations.json`: 8 associations, filled by the team from each association's website (data-collection document → `scripts/import_cards.py`). Unknown information is stored as `unknown` and shown as "(unknown)", never guessed. `knowledge/DATA_NOTES.md` lists the sources and every correction made after the import.
- `knowledge/docs/<slug>.txt`: text copied from the association's website, searched for open questions.
