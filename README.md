# Mr. White

A voice-controlled chatbot that answers with hand-written rules and runs speech recognition offline.

![Mr. White web interface](docs/screenshot.png)

## What it is (and isn't)

We built Mr. White as a model-based reflex agent for a university AI course. Vosk handles offline speech-to-text and is the only machine-learning component in the project. Everything after speech becomes text is plain Python: text normalization, regular expressions, an AST-based math evaluator, and a small session dictionary. There is no LLM, no generative AI, and no cloud service anywhere at runtime.

## Quick start (Linux)

Tested on Debian 13 with Python 3.13. Windows and macOS are untested.

1. Install the system packages needed for virtual environments, PyAudio builds, and PipeWire audio routing:

   ```bash
   sudo apt install python3-venv portaudio19-dev pipewire-alsa
   ```

2. Create and activate a virtual environment, then install dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python3 -m pip install -r requirements.txt
   ```

3. Download the offline English Vosk model into `models/`:

   ```bash
   python3 tools/download_model.py
   ```

4. Start the local web UI (binds to `127.0.0.1:8000` only):

   ```bash
   python3 -m app
   ```

   Pass `--list-mics` to print device indices, or `--mic <index>` to pick one.

5. Or open `Mr_White.ipynb`, select the `.venv` kernel, run the cells top to bottom, and let the last cell start the terminal loop.

## Using it

Examples you can say or type:

- `Hello Mr. White`
- `My name is Ada`, then `What is my name?`
- `What is twelve times twelve?` or `5 + 3`
- `Tell me a joke`, then `another one`
- `Tell me a strange fact`
- `What time is it?` or `What is the date today?`
- `Roast me` or `I feel stressed`
- `What can you do?`

Voice commands to switch personality:

- `normal`: `return to normal`, `normal mode`, `reset personality`
- `sarcastic`: `be sarcastic`, `activate sarcasm`, `sarcasm mode`
- `mysterious`: `be mysterious`, `mysterious mode`, `mystery mode`
- `philosophical`: `philosopher mode`, `philosophical mode`, `be philosophical`
- `serious`: `be serious`, `serious mode`, `stop joking`

How to stop him:

- Web UI: click Stop in the dock (keeps memory), or say or type `goodbye` or `exit`.
- Notebook: say `goodbye` or `exit`, or click the Interrupt button.

## How it works

The microphone streams 16 kHz audio into Vosk offline. Each recognized utterance is normalized (lowercase, apostrophes removed, punctuation spaced out while keeping math symbols). An ordered table of 19 rules runs from top to bottom and stops at the first match; the safety rule runs first in every mode. Matched rules read and update a single `session` dictionary (name, mode, counters, recent history, shuffle bags). Replies are drawn from per-mode pools, falling back to `normal` when a mode does not override a category. Details live in [Mr_White.ipynb](Mr_White.ipynb).

```text
Mic / text -> Vosk (offline) -> normalize -> 19 ordered rules + session -> reply
```

## Project layout

```text
mr-white/
  Mr_White.ipynb      # Graded notebook deliverable with theory, code, and terminal loop
  README.md           # This file
  requirements.txt    # Direct Python dependencies pinned from the working .venv
  core/               # Agent logic and offline Vosk speech module (no UI code)
  app/                # Local FastAPI/WebSocket server and single-file static UI
  tests/              # Automated pytest suite and browser layout check script
  tools/              # Model download script (standard library only)
  docs/               # Web UI screenshot
```

## Tests

With `.venv` active, run:

```bash
python3 -m pytest -q
```

Latest run: `63 passed, 2 warnings` (no microphone or Vosk model required; the web server tests use a stub speech module).

- `test_knowledge_base.py` (16): list sizes, regex checks, and safety pattern
- `test_math.py` (25): spoken and typed arithmetic, division by zero, and rejected inputs
- `test_personality.py` (7): mode coverage, fallback to `normal`, and voice commands
- `test_state.py` (2): shuffle bag non-repetition and text normalization
- `test_engine.py` (1): 36-turn stateful conversation covering rule order and memory
- `test_server.py` (9): HTTP page checks, Origin check, WebSocket turns, and streaming logic
- `test_layout_structure.py` (2): CSS grid and layout script checks
- `test_package_purity.py` (1): ensures `core/` has no `print()`, `input()`, or `colorama`

## Troubleshooting

- **Silent microphone:** confirm ALSA routes through PipeWire (`pipewire-alsa` installed), check your input is unmuted in system sound settings, and test device indices with `python3 -m app --list-mics`.
- **PyAudio fails to build:** install `portaudio19-dev`, then re-run `python3 -m pip install -r requirements.txt`.
- **Wrong model path:** `core/speech.py` looks in `models/vosk-model-small-en-us-0.15/` by default. Re-run `python3 tools/download_model.py`, or set `MR_WHITE_MODEL` to another model folder name or absolute path.
- **Speech accuracy:** speak at normal volume close to the mic. The small model (~40 MB) handles short clear phrases best and sometimes mishears numbers or homophones. For better accuracy at higher RAM and disk cost (~128 MB download), run `python3 tools/download_model.py --model lgraph` and set `MR_WHITE_MODEL=vosk-model-en-us-0.22-lgraph`.

## Known limitations

- Rule-based matching only handles phrasings covered by its regexes; anything else falls back to a generic reply.
- Memory lasts only for the current session and resets on restart (history keeps the last 20 lines).
- Speech input has no text-to-speech output; Mr. White replies in text only.
- One shared session backs all open browser tabs.
- Tested only on Debian 13 with Python 3.13; Windows and macOS are untested.
- **Local use only:** the server binds to `127.0.0.1` and has no authentication or TLS.

## Team and credits

- Team members: [fill in]
- Course: [fill in]
- Instructor: [fill in]
- AI-assistance disclosure: [fill in]
- License: [fill in]
- Speech recognition: Vosk (`vosk-model-small-en-us-0.15` / `vosk-model-en-us-0.22-lgraph`, Alpha Cephei)
