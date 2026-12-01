# Association data: sources and cleaning notes

The team collected the data on 30 November and 1 December 2026 from each association's own website, in a shared data-collection document (one card per association). `scripts/import_cards.py` converts that document into `associations.json` and `docs/<slug>.txt`.

8 associations are included:

| Association | Category | Website |
|---|---|---|
| SDVN Dance Fever | creative | https://sdvndancefever.nl/ |
| NSAV 't Haasje | sports | https://haasjeatletiek.nl/en/ |
| Study Association Thalia | study | https://thalia.nu/ |
| SFV De Cycloop | creative | https://www.decycloop.com/en |
| NSLTC Slow | sports | https://slow-tennis.nl/ |
| KUNST | sports | https://www.turnverenigingkunst.nl/en/home-english/ |
| SV CognAC | study | https://svcognac.nl |
| ESN Nijmegen | international | https://esnnijmegen.nl/ |

## Cleaning done after the import (1 December 2026)

Only information from the cards themselves was used; nothing was added from outside or guessed.

- The card named "THE BATAVIERENRACE" contained only information about the athletics association NSAV 't Haasje, so it was renamed.
- Thalia was entered twice; the two cards were merged into one entry.
- The ESN Nijmegen card had no name, category or keywords; these were taken from its own text ("We are an international student organisation in Nijmegen").
- KUNST had the category "Sport, creative"; it is a gymnastics association, so it is listed under sports.
- SV CognAC had no summary; it was written from its website text.
- Summaries were shortened to one or two sentences, so the bot's lists stay readable.
- Search keywords were cleaned: generic words such as "study", "fun" or "social" were replaced by more specific ones (e.g. the study programme of a study association), so that one association doesn't match every question.
- "Not available", "Not applicable" and empty fields are stored as `unknown`; the bot shows them as "(unknown)" and refers the student to the association.
- Spelling fixes ("Ditch" → "Dutch", "ad" → "and") and one date format.
- Long contact lists were reduced to the address for general questions.

Fields that are still unknown: language (SDVN Dance Fever, SFV De Cycloop, NSLTC Slow), cost (NSLTC Slow), meeting times (SFV De Cycloop, SV CognAC, ESN Nijmegen) and vibe (SV CognAC, ESN Nijmegen).
