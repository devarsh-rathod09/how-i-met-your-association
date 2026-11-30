"""Convert the team's data-collection Google Doc into the chatbot's knowledge.

Usage (in the Codespace):
    1. In Google Docs: File > Download > Microsoft Word (.docx)
    2. Drag the .docx into the Codespace file explorer (repo root)
    3. pip install python-docx        (only the first time)
    4. python scripts/import_cards.py "How I Met Your Association_ data collection.docx"

It reads every association card (a 2-column table: Field | Your answer),
skips the made-up example card and empty cards, and writes:
    knowledge/associations.json         structured data per association
    knowledge/docs/<slug>.txt           the copied website text

Run it again whenever the doc changes; it overwrites both outputs.
"""

import json
import re
import sys
from pathlib import Path

try:
    from docx import Document
except ImportError:
    sys.exit("python-docx is missing. Run: pip install python-docx")

ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "knowledge" / "associations.json"
OUT_DOCS = ROOT / "knowledge" / "docs"

FIELD_MAP = {
    "association name": "name",
    "category": "category",
    "interests (keywords)": "interests",
    "summary": "summary",
    "vibe": "vibe",
    "language": "language",
    "cost": "cost",
    "how to join": "how_to_join",
    "when they meet": "meets",
    "contact": "contact",
    "website": "website",
    "date checked": "date_checked",
    "website text (copied)": "website_text",
}
CATEGORIES = {"sports", "creative", "social", "study", "international"}
CATEGORY_ALIASES = {"sport": "sports", "culture": "creative", "music": "creative",
                    "art": "creative", "studies": "study", "internationals": "international"}


def slugify(text: str) -> str:
    text = text.lower().replace("'", "").replace("’", "")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def clean(text: str) -> str:
    return re.sub(r"[ \t]+", " ", text.replace("\xa0", " ")).strip()


def read_cards(path: str):
    doc = Document(path)
    for table in doc.tables:
        rows = [[clean(c.text) for c in r.cells] for r in table.rows]
        if not rows or len(rows[0]) != 2 or [h.lower() for h in rows[0]] != ["field", "your answer"]:
            continue  # not an association card
        card = {}
        for field, value in rows[1:]:
            key = FIELD_MAP.get(field.lower())
            if key:
                card[key] = value
        yield card


def main(path: str) -> None:
    associations, problems = [], []
    OUT_DOCS.mkdir(parents=True, exist_ok=True)
    for old in OUT_DOCS.glob("*.txt"):
        old.unlink()

    for card in read_cards(path):
        name = card.get("name", "")
        if not name or "(fictional)" in name.lower():
            continue  # empty card or the example card
        category = card.get("category", "").lower().strip()
        category = CATEGORY_ALIASES.get(category, category)
        if category not in CATEGORIES:
            problems.append(f"{name}: category '{card.get('category', '')}' is not one of {sorted(CATEGORIES)}")
        entry = {
            "name": name,
            "slug": slugify(name),
            "category": category,
            "interests": [w.strip().lower() for w in re.split(r"[,;]", card.get("interests", "")) if w.strip()],
        }
        for key in ["summary", "vibe", "language", "cost", "how_to_join", "meets",
                    "contact", "website", "date_checked"]:
            entry[key] = card.get(key) or "unknown"
            if not card.get(key):
                problems.append(f"{name}: '{key}' was left empty (saved as 'unknown')")
        if not entry["interests"]:
            problems.append(f"{name}: no interest keywords, so it can only be found by name or category")
        text = card.get("website_text", "")
        if text:
            (OUT_DOCS / f"{entry['slug']}.txt").write_text(f"{name}\n{text}\n", encoding="utf-8")
        else:
            problems.append(f"{name}: no website text, so open questions about it can't be answered")
        associations.append(entry)

    OUT_JSON.write_text(json.dumps(associations, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Imported {len(associations)} associations into {OUT_JSON.relative_to(ROOT)}")
    print(f"Website texts: {len(list(OUT_DOCS.glob('*.txt')))} files in {OUT_DOCS.relative_to(ROOT)}")
    if problems:
        print("\nCheck these with your teammates:")
        for p in problems:
            print(f"  - {p}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
