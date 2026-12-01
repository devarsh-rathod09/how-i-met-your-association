# Testing guide

## Run it in a Codespace

1. On GitHub: open the repository → green **Code** button → **Codespaces** → open (or create) a codespace on the branch you want to test.
2. If there is no `.env` file in the root folder, create one with a single line: `RASA_LICENSE=<your licence key>`.
3. In the terminal:
   ```bash
   source .venv/bin/activate
   rasa data validate
   rasa train
   ./run.sh
   ```
4. Open the **Ports** tab and open the address for port **5000**. The bot should greet you by itself.
5. To start a new conversation, use the clear button at the top right of the chat.

Every browser gets its own conversation, so several people can test at the same time.

## Automatic tests

```bash
rasa test e2e e2e_tests/
```

18 tests: a happy-path and a repair test for each flow (evaluation plan, Sub-assignment 6). They use the LLM, so rerun a failing test once before changing anything.

## Test conversations (for checking the bot and for the report screenshots)

Clear the chat before each one. They use associations from our data (knowledge/associations.json).

### Happy paths

**H1. Find by interest, then details** (sample dialogue use case 1; Stage 2)
1. `Hey, I want to join an association to meet new people, but I don't know where to start` → asks what you're looking for
2. `I like tennis and photography` → list of matches, then "Want to know more about one, compare them, or see more?"
3. `tell me about the second one` → details card, then "Want help preparing your first visit?"
4. `no` → "Is there anything else I can help you with?"

**H2. Compare, asking a question first** (use case 2; Stage 2)
1. `I can't decide between NSLTC Slow and 't Haasje` → "One thing first: what matters most to you…"
2. `the cost` → comparison with the cost first, then "Which one appeals to you?"
3. `NSLTC Slow` → details card

**H3. Social setting and doubts** (use case 3; Stage 3)
1. `Is NSLTC Slow welcoming to international students? Do I need to speak Dutch?`
2. `and what does it cost?`
3. `is there a drinking culture?`

**H4. Orientation into Fit** (Stage 1 → Stage 2)
1. `What's a student association?` → explanation, then "Shall we find one that fits you?"
2. `yes` → "What are you looking for…"
3. `something social`

**H5. First contact** (Stage 4)
1. `I'm nervous about going to my first training` → "That's understandable! Which association did you find?"
2. `NSLTC Slow` → "What feels hardest…"
3. `mostly arriving alone` → tip, then "Shall I write a short message…?"
4. `yes` → drafted message, then "Want to change anything?"
5. `add that I don't speak Dutch` → updated message
6. `no` → "How do you feel about going now?"
7. `good actually` → "Love that! Good luck…"

### Repair paths

| # | Type | Type this | Expected |
|---|---|---|---|
| R1 | Vague answer | `help me find an association` → `I don't know` | "No worries! Do you like something active, something social, or something more relaxed?" |
| R2 | Follow-up question | → `something active` | "Nice! Which sport…?" |
| R3 | No match | `find me an association` → `I like rugby` | "I unfortunately couldn't find that. The closest kind is sports…" |
| R4 | Typo | `what is Cyclop?` | "I'm guessing you mean SFV De Cycloop" |
| R5 | Unknown name | `tell me about Tandem` | says it's not in the list, suggests others, asks again |
| R6 | Correction | `find me an association` → `I like tennis` → `actually, I meant photography` | "Got it, I've changed that." and a new list |
| R7 | Interruption | `find me an association` → `wait, do I need to speak Dutch?` | answers, then "Anyway, back to where we were:" and the question again |
| R8 | Cancel | `compare two associations` → `never mind` | "No problem, I've dropped that." |
| R9 | Repetition | after any answer: `sorry, what did you say?` | repeats its last message |
| R10 | Not understood | `asdfgh` three times | asks to rephrase twice, then points to the Radboud website |
| R11 | Off-topic | `what's the weather today?` | short reply, back to associations |
| R12 | Unknown info | `can I bring my dog to KUNST?` | "I'm not sure about that. It's best to ask KUNST directly…" |

## How this was tested before the pilot

Before handing over, the flows were checked with Rasa Pro 3.22.2's validator and run through Rasa's real dialogue engine and e2e test runner: all 18 tests and the conversations above passed. In that check the LLM's understanding was scripted (the hosted LLM was not reachable from the test machine), so how the real LLM interprets free text still needs the checks above in the Codespace.
