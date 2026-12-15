# Mr. White

> **Primary Deliverable Note:** [`Mr_White.ipynb`](Mr_White.ipynb) is the primary graded deliverable for the Fundamentals of Artificial Intelligence course. The `mr_white/` Python package and `app/` local web interface wrap that exact symbolic rule-based engine without modifying the notebook.

Mr. White is a rule-based, voice-controlled conversational agent powered offline by [Vosk](https://alphacephei.com/vosk/) for speech-to-text. There is **no generative AI, no LLM, and no cloud API** anywhere in the application.

## Setup

1. Ensure Python 3.13 and the local virtual environment (`.venv`) are active:
   ```bash
   source .venv/bin/activate
   ```
2. Verify the offline Vosk model is present at:
   ```text
   models/vosk-model-small-en-us-0.15/
   ```
3. Install notebook and web dependencies (if not already installed in `.venv`):
   ```bash
   python3 -m pip install -r requirements.txt -r requirements-web.txt
   ```

## Running the Web UI

Start the local server (bound strictly to `127.0.0.1`):

```bash
source .venv/bin/activate
python3 -m app
```

Open the printed URL (`http://127.0.0.1:8000`) in your browser. Pass `--port <port>` to use a different local port.

## Running Automated Tests

All engine tests (ported from Checkpoints 3A & 3B of the notebook) and WebSocket controller tests (using an injected `FakeSpeech` double, no microphone or model required) run via `pytest`:

```bash
source .venv/bin/activate
python3 -m pytest -v
```

## Architecture

```text
+-----------------------------------------------------------------------------+
| Browser UI (app/static/: index.html, styles.css, app.js)                    |
|  - Audio-reactive orb (idle / listening / hearing / processing / replying)  |
|  - Noir transcript + CSS-variable themes + plain crisis rendering           |
|  - Collapsible "Under the hood" pipeline, matched rule, memory & history    |
+--------------------------------------+--------------------------------------+
                                       |  ws://127.0.0.1:8000/ws (Origin-checked)
                                       v
+-----------------------------------------------------------------------------+
| Local Backend (app/server.py, app/__main__.py — FastAPI + uvicorn)          |
|  - Binds 127.0.0.1 only; strict local CSP; zero external runtime requests   |
|  - AgentController: serialises session access with threading.Lock           |
|  - Voice worker thread: stop_event + 1.5s listen timeout + chunk level tap  |
+--------------------------------------+--------------------------------------+
                                       |
                                       v
+-----------------------------------------------------------------------------+
| Extracted Core Package (mr_white/)                                          |
|  - knowledge_base.py : jokes, sarcasm, facts, safety rule                   |
|  - state.py          : session memory, shuffle-bag pick(), normalize_text() |
|  - personality.py    : 6 personality pools, mode commands, say()            |
|  - math_engine.py    : spoken-to-digit normaliser + AST-whitelisted eval    |
|  - engine.py         : ordered RULES table & respond(text) -> (rule, reply) |
|  - speech.py         : offline Vosk recognizer & QuietMicrophone helpers    |
+-----------------------------------------------------------------------------+
```

## Manual Verification Checklist

1. **Start:** Run `python3 -m app`, open `http://127.0.0.1:8000`, verify status strip shows standby/connected telemetry and **Start listening** switches the orb to `LISTENING` with the Vosk model loaded and ambient threshold calibrated.
2. **Speak:** Speak a greeting, question, or arithmetic phrase into the microphone; verify the orb transitions through `HEARING` -> `PROCESSING` -> `REPLYING`, live mic levels animate at ~15–20 Hz, the transcript shows `YOU` and `MR. WHITE`, and **Under the hood** highlights `Microphone -> Vosk -> Normalise -> Rules -> Personality -> Output`.
3. **Stop:** Click **Stop listening**; verify listening stops promptly (~1–2 seconds), `Mic` returns to `Offline`, and session memory (`Name`, `Turns`, `History`) is preserved.
4. **Type:** Enter messages in the text fallback box (e.g., `my name is Ada`, `what is twelve times five`, `tell me a joke`) and verify `Normalise -> Rules -> Personality -> Output` lights up and responses appear properly with line breaks preserved.
5. **Change mode:** Click personality mode chips (`Normal`, `Sarcastic`, `Mysterious`, `Philosophical`, `Serious`) or switch via voice/text commands and verify the theme palette updates smoothly.
6. **Reset:** Click **Reset memory** and verify transcript entries, name, counters, and history buffer clear cleanly.
7. **Kill mic:** Mute, unplug, or simulate an unavailable microphone before clicking **Start listening**; verify an error banner appears without crashing the server and typed mode remains fully functional.
