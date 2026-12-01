# How I Met Your Association

A Rasa CALM chatbot that helps new and international students at Radboud University find a student association that fits them. It is the group project of Devarsh Rathod, Nachammai Ramanathan and Jasper van Roessel for *Human-centered and Inclusive Conversational Design* (NWI-IMK016).

**What it can do** (the four stages of our conversation flow diagram):

1. **Orientation**: explain the kinds of associations (study, student, sports, culture, international).
2. **Fit**: find associations that match your interests, show details, compare two of them.
3. **Doubts**: answer worries such as language, cost, drinking culture, being the only international, what to bring. This can interrupt any other stage.
4. **First contact**: tips for a first visit and a drafted message to send.

**Where to look**

| Path | What it contains |
|---|---|
| [`docs/DESIGN_TRACE.md`](docs/DESIGN_TRACE.md) | How every earlier assignment (persona, use cases, dialogues, flow diagram, feedback, evaluation plan) maps to the code, including deliberate changes |
| [`docs/flowchart.pdf`](docs/flowchart.pdf) | Our conversation flow diagram (Sub-assignment 5) |
| `data/flows.yml` | The flows, one per stage, with the diagram box quoted above each step |
| `data/patterns.yml` | Opening message, fallback, "Continue?" and other repair patterns |
| `domain.yml` | Slots and all fixed bot texts |
| `actions/actions.py` | Custom actions (each names the diagram box it implements) |
| `actions/content.py` | Fixed answers from the diagram (association types, doubts, first-visit tips) |
| `actions/knowledge.py` | Lookups in the association data: interest matching, typo-tolerant names, retrieval over website text |
| `knowledge/` | Association data for 8 Radboud associations (`associations.json`), copied website texts (`docs/`) and how the data was collected and cleaned (`DATA_NOTES.md`) |
| `scripts/import_cards.py` | Converts the team's data-collection document into `knowledge/` |
| `e2e_tests/` | Rasa end-to-end tests: a happy-path and a repair test for each flow |

**Testing**

```bash
rasa data validate
rasa test e2e e2e_tests/
```

The end-to-end tests use the LLM, so a test can occasionally fail because the LLM understood a sentence differently. Rerun once before changing anything.

---


# Getting Started
It's recommended to run this repository in GitHub Codespaces (in GitHub, press the green 'Code' button and then Codespaces). If you prefer to work in VS Code or another IDE, you need to manually run these commands:

```
pip install -U pip uv
uv venv
source .venv/bin/activate
uv pip install --extra-index-url https://europe-west3-python.pkg.dev/rasa-releases/rasa-pro-python/simple rasa-pro
uv pip install -r requirements.txt
```

Create a file called `.env` containing your license key:
```
RASA_LICENSE=<the Rasa license key you received when creating your developer account>
```

---

## Installation
**Train the Rasa model**

   ```bash
   rasa train
   ```

---

## Running the Application

You can run the application in two ways:

### Option 1: Using the convenience script

```bash
./run.sh
```

This script will:

- Start the Rasa server with proper CORS settings on port 5005
- Start the Flask server (frontend) on port 5000
- Press `Ctrl+C` to stop both servers

### Option 2: Starting servers manually

1. **Start the Flask server**

   ```bash
   python app.py
   ```

2. **Start the Rasa server (in a separate terminal)**

   ```bash
   rasa run --enable-api --cors "*"
   ```

   > **IMPORTANT**: The `--cors "*"` parameter is essential for the frontend to communicate with the Rasa API. Without it, you'll encounter CORS errors in your browser.

3. **Access the application**

   Open your browser and navigate to `<your-codespace-id-xxxxx>-5000.app.github.dev` if you are running the app in Github codespaces, or `http://localhost:5000` if you are running it locally.

---
