# Mr. White

> **Primary Deliverable Note:** [`Mr_White.ipynb`](Mr_White.ipynb) is the primary graded deliverable for the Fundamentals of Artificial Intelligence course. The `mr_white/` package and `app/` local web interface wrap that exact symbolic rule-based engine without modifying the notebook.

Mr. White is a rule-based, voice-controlled conversational agent powered offline by Vosk for speech-to-text. There is **no generative AI, no LLM, and no cloud API** anywhere.

## Run with One Command

```bash
.venv/bin/python3 -m app
```

Then open `http://127.0.0.1:8000` in your browser. (The server binds to `127.0.0.1` only. Use `--list-mics` and `--mic <index>` if you want to select a specific input microphone.)

## Setup & Tests

1. Activate the virtual environment and verify an offline English Vosk model is present in `models/` (the web app automatically prefers `models/vosk-model-en-us-0.22-lgraph/` and falls back to `models/vosk-model-small-en-us-0.15/`):
   ```bash
   source .venv/bin/activate
   python3 -m pip install -r requirements.txt -r requirements-web.txt
   ```
2. Run all tests (ported notebook Checkpoints 3A & 3B plus FastAPI/WebSocket tests using a `FakeSpeech` stub):
   ```bash
   .venv/bin/python3 -m pytest -v
   ```

## Architecture

- **`mr_white/`** — Pure Python package extracted from `Mr_White.ipynb`:
  - `knowledge_base.py`, `state.py`, `personality.py`, `math_engine.py`, `engine.py`, `speech.py`
- **`app/server.py` & `app/__main__.py`** — FastAPI + single `/ws` WebSocket server:
  - Streams 16 kHz microphone audio directly into Vosk (`stream_listen`) on a background thread (avoiding startup blackouts and clipped word starts), serialises shared `session` access with a `threading.Lock`, taps chunks in memory for live orb levels, and checks WebSocket `Origin`.
- **`app/static/index.html`** — Single-file dark noir UI (inline CSS & JS, zero external network requests):
  - Audio-reactive orb, Start/Stop button, text fallback input, typed-out replies preserving line breaks, plain rendering for crisis replies, six personality theme buttons, last matched rule label, and Reset memory button.

## Manual Checklist

1. **Start:** Click **Start**, verify the orb reacts to microphone volume.
2. **Speak:** Speak a phrase and verify `YOU` and typed-out `MR. WHITE` replies appear with the matched rule badge.
3. **Stop:** Click **Stop** and verify the microphone releases promptly while memory stays intact.
4. **Type:** Type in the text box and confirm replies work with or without a microphone.
5. **Change mode:** Click any of the six mode buttons and check the colour theme updates smoothly.
6. **Reset:** Click **Reset memory** and verify the transcript clears and session resets.
7. **Kill mic:** Disconnect/mute the microphone before clicking **Start**; verify an error message appears while typed mode keeps working.
