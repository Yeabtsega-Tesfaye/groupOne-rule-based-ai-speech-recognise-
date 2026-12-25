# Mr. White — Rule-Based AI & Speech Recognition Assistant

Mr. White is a rule-based, voice-controlled conversational agent designed as a model-based reflex agent for the Fundamentals of Artificial Intelligence course. Speech-to-text is performed offline using Vosk, which is the only machine-learning component in the system. All subsequent processing—text normalization, ordered regular-expression rule matching, AST-based arithmetic evaluation, session memory management, and personality-based response selection—is implemented in plain Python with no generative AI, large language models, or external cloud AI services at runtime.

![Mr. White web interface](docs/screenshot.png)

## Academic Information

- **Institution:** Woldia University (Department of Software Engineering)
- **Group:** Group 1
- **Instructor:** Seid M.
- **Submission Date:** December 25, 2026

## Group Members

| No. | Name | ID |
| --- | --- | --- |
| 1 | Yeabtsega | WDU161299 |
| 2 | Teshome | WDU161207 |
| 3 | Etsegenet | WDU160512 |
| 4 | Getasil | WDU160614 |
| 5 | Samrawit | WDU161055 |
| 6 | Tamenech | WDU161169 |
| 7 | Yordanos | WDU161355 |
| 8 | Esrael | WDU160501 |
| 9 | Yetnayet | WDU161314 |
| 10 | Biniyam | WDU160314 |
| 11 | Yetemegn | WDU161313 |
| 12 | Zerihun | WDU161383 |

## Key Features & Architecture

```text
Microphone / Text Input
  -> Vosk Offline Speech-to-Text (core/speech.py)
  -> Text Normalization (core/state.py)
  -> Ordered 19-Rule Inference Engine + Session State (core/engine.py)
  -> Specialized Handlers: Math (core/math_engine.py), Knowledge Base (core/knowledge_base.py),
     Personality Response Pools (core/personality.py)
  -> Local Web UI (app/server.py, app/static/index.html) or Notebook Terminal UI (Mr_White.ipynb)
```

### Core Package (`core/`)

The `core/` package contains all agent logic and speech processing with no terminal or web UI dependencies (enforced by `tests/test_package_purity.py`):

- **`core/engine.py`** — Implements the ordered 19-rule inference engine (`RULES`, first match wins) and the main `respond(raw_text, state=None)` entry point returning `(rule_name, reply)`. Handles safety screening first (`crisis`), followed by farewell/exit detection, mode switching, additional pattern-triggered rules, name storage/recall, session-memory queries, arithmetic evaluation, local time/date queries, roasts, follow-up repetition (`more`), jokes, facts, agent information, help, emotion detection, gratitude, and greetings. Includes wake-word stripping (`mr white` / `mister white`) and filler-utterance filtering (`IGNORED_UTTERANCES`).
- **`core/knowledge_base.py`** — Stores static response content separately from control flow: 24 jokes (`JOKES`), 22 sarcastic lines (`SARCASM`), 24 general-knowledge facts (`FACTS`), the priority safety pattern and calm response (`CRISIS_PATTERN`, `CRISIS_RESPONSE`), and additional pattern-triggered entries (`EASTER_EGGS`).
- **`core/math_engine.py`** — Safe, AST-based arithmetic evaluator (`solve_math()`) for spoken and typed expressions. Converts English number words (including decimals using `point`) and spoken operators (`plus`, `minus`, `times`, `multiplied by`, `divided by`, `over`) to normalized syntax, repairs common operator-adjacent speech homophones (`to`, `too`, `for`, `won`, `ate`), and walks only allowed AST nodes (`int`/`float`, `+`, `-`, `*`, `/`, unary `+`/`-`). Rejects `eval()`, exponentiation (`**`), function calls, division by zero, and expressions exceeding 80 characters.
- **`core/personality.py`** — Manages mode-specific response pools (`PERSONALITIES`), fallback inheritance to `normal` (ensuring empathetic emotional-support replies remain consistent across modes), safe placeholder substitution (`_SafeDict`), `set_mode()`, `say()`, and voice-command detection (`detect_mode_command()`).
- **`core/speech.py`** — Offline Vosk speech-to-text integration and microphone helpers. Supports continuous 16 kHz streaming (`stream_listen()`) to avoid clipping opening syllables, plus phrase-based polling (`listen()`). Audio is processed strictly in memory—never saved to disk or logged beyond recognized text. Default model directory is `models/vosk-model-small-en-us-0.15`, overridable with the `MR_WHITE_MODEL` environment variable (folder name under `models/` or absolute path) and `MR_WHITE_MIC_INDEX`.
- **`core/state.py`** — Manages the in-memory `session` dictionary (`new_session()`, `reset_session()`), bounded conversation history (`MAX_HISTORY = 20` via `remember()`), shuffle-bag non-repeating selection (`pick()`), and regex-safe input normalization (`normalize_text()`).

### Web Application (`app/`)

- **`app/server.py`** — FastAPI and WebSocket backend (`MrWhiteBridge`, `create_app`, `app`) with thread-safe access to the shared session (`session_lock`). Serves two endpoints:
  - `GET /` — Returns `app/static/index.html`.
  - `WS /ws` — Origin-checked WebSocket (`is_local_origin()` accepts only loopback origins: `127.0.0.1`, `localhost`, `::1`; external origins are closed with code `1008`). Accepts JSON commands `start`, `stop`, `text`, `reset_memory`, and `set_mode`; broadcasts `status`, `session`, `level`, `partial`, `heard`, `reply`, and `error` events.
- **`app/__main__.py`** — Command-line entry point for the local web server. Binds strictly to `127.0.0.1:8000` (local use only, no authentication or TLS) and provides `--list-mics` and `--mic <index>`.
- **`app/static/index.html`** — Self-contained single-file web interface served locally with zero external CDNs, remote fonts, or remote scripts. Uses DOM text rendering (`textContent`, never `innerHTML`). Features a top status bar, voice-level bar visualizer (`BarStage`), bounded subtitle stage with overflow handling, calm plain rendering for `crisis` replies (no theme change, glitch, or animation), control dock, slide-over conversation log drawer, and keyboard shortcuts overlay.

### Utilities & Notebook

- **`tools/download_model.py`** — Standard-library-only utility for downloading and verifying official offline English Vosk models from Alpha Cephei into `models/`. Supports `--model small` (default, `vosk-model-small-en-us-0.15`) and `--model lgraph` (`vosk-model-en-us-0.22-lgraph`), validates zip integrity, guards against unsafe archive paths, checks free disk space, and skips downloading if the model directory is already present.
- **`Mr_White.ipynb`** — Self-contained interactive Jupyter notebook version containing the academic cover sheet, PEAS agent theory, full implementation, inline verification cells, optional microphone diagnostics, typed chat mode (`text_chat()`), and voice loop (`start_mr_white()`).

### Supported Voice Commands (Standard Personality Modes)

- **Normal:** `return to normal`, `normal mode`, `be normal`, `reset personality`, `default mode`
- **Sarcastic:** `activate sarcasm`, `sarcasm mode`, `sarcastic mode`, `be sarcastic`, `enable sarcasm`
- **Mysterious:** `become mysterious`, `be mysterious`, `mysterious mode`, `mystery mode`
- **Philosophical:** `philosopher mode`, `philosophical mode`, `philosophy mode`, `be philosophical`
- **Serious:** `be serious`, `serious mode`, `act serious`, `stop joking`, `stop being funny`

Example utterances include: `Hello Mr. White`, `My name is Ada`, `What is my name?`, `What is twelve times twelve?`, `5 + 3`, `Tell me a joke`, `another one`, `Tell me a strange fact`, `What time is it?`, `What is the date today?`, `Roast me`, `I feel stressed`, and `What can you do?`.

## Project Structure

```text
.
├── AGENTS.md                  # Repository development guidelines
├── Mr_White.ipynb             # Academic notebook deliverable (standalone version)
├── README.md                  # Project documentation
├── requirements.txt           # Pinned Python dependencies
├── .gitignore                 # Git ignore rules
├── app/
│   ├── __init__.py
│   ├── __main__.py            # Local web server CLI (127.0.0.1:8000)
│   ├── server.py              # FastAPI + WebSocket bridge
│   └── static/
│       └── index.html         # Single-file offline web UI
├── core/
│   ├── __init__.py            # Public package exports
│   ├── engine.py              # Ordered 19-rule inference engine
│   ├── knowledge_base.py      # Static jokes, facts, sarcasm, safety rule
│   ├── math_engine.py         # Safe AST arithmetic evaluator
│   ├── personality.py         # Personality pools and mode commands
│   ├── speech.py              # Offline Vosk STT and microphone wrapper
│   └── state.py               # Session memory, shuffle bag, normalization
├── docs/
│   └── screenshot.png         # Web interface preview image
├── tests/
│   ├── check_layout.js        # Browser console layout verification script
│   ├── test_engine.py         # Multi-turn stateful conversation test
│   ├── test_knowledge_base.py # Knowledge base sizes, regexes, safety rule
│   ├── test_layout_structure.py # CSS grid and layout script checks
│   ├── test_math.py           # Spoken and typed arithmetic tests
│   ├── test_package_purity.py # Verifies core/ has no print/input/colorama
│   ├── test_personality.py    # Mode coverage, fallback, and commands
│   ├── test_server.py         # HTTP, Origin, WebSocket, and streaming tests
│   └── test_state.py          # Shuffle-bag and normalization tests
└── tools/
    └── download_model.py      # Standard-library Vosk model downloader
```

## Installation & Setup (Cross-Platform)

### Prerequisites

- **Python 3.10+** (tested with Python 3.13; `audioop-lts` is installed automatically on Python 3.13+) and `pip`
- **System PortAudio library** (required when building `PyAudio` from source on platforms without prebuilt wheels; install via your OS package manager—for example `portaudio` via Homebrew on macOS or the PortAudio development package via your Linux distribution's package manager)
- **Working microphone** (optional; typed input and the automated test suite run without audio hardware)
- **Node.js** (optional; used only for syntax-checking `tests/check_layout.js`)

### 1. Clone the Repository

```bash
git clone https://github.com/Yeabtsega-Tesfaye/groupOne-rule-based-ai-speech-recognise-.git
cd groupOne-rule-based-ai-speech-recognise-
```

### 2. Create and Activate a Virtual Environment

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt):**

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
```

### 3. Install Python Dependencies

```bash
python -m pip install -r requirements.txt
```

*(On Linux/macOS outside an activated virtual environment, replace `python` with `python3`.)*

### 4. Download the Offline Vosk Speech Model

Download the default compact English model (`vosk-model-small-en-us-0.15`, requires at least 200 MB free disk space):

```bash
python tools/download_model.py
```

For higher recognition accuracy at greater disk and memory cost (`vosk-model-en-us-0.22-lgraph`, requires at least 500 MB free disk space):

```bash
python tools/download_model.py --model lgraph
```

To use the larger model at runtime, set the `MR_WHITE_MODEL` environment variable:

```bash
# Linux / macOS
export MR_WHITE_MODEL=vosk-model-en-us-0.22-lgraph

# Windows (PowerShell)
$env:MR_WHITE_MODEL="vosk-model-en-us-0.22-lgraph"
```

## Running the Application & Notebook

### Web Application

With the virtual environment activated, start the local web server:

```bash
python -m app
```

Open `http://127.0.0.1:8000` in your browser. The server binds to `127.0.0.1` only.

Optional CLI flags:

```bash
python -m app --list-mics      # Print available PortAudio input device indices and exit
python -m app --mic <index>    # Select a specific microphone device index
```

You can also select a default microphone via `MR_WHITE_MIC_INDEX`. To end a voice session, click Stop in the dock or say/type `goodbye` or `exit`.

### Jupyter Notebook (`Mr_White.ipynb`)

1. Open `Mr_White.ipynb` from the repository root in a Jupyter-compatible environment (or install `notebook`/`jupyterlab` separately, as `requirements.txt` pins `ipykernel` for the kernel).
2. Select the `.venv` Python kernel.
3. Run all cells sequentially from top to bottom.
4. The final cell launches `start_mr_white()` for voice interaction. To test without a microphone, uncomment `text_chat()` in the text-only cell before Section 10.
5. Say `goodbye`/`exit` or interrupt the kernel to stop.

## Running Tests

With the virtual environment activated, execute the Python test suite (no microphone or Vosk model required; server tests use an in-memory speech double):

```bash
python -m pytest -q
```

To run an individual test file, such as the package purity check:

```bash
python -m pytest tests/test_package_purity.py -q
```

Test modules:

| Test File | Coverage |
| --- | --- |
| `tests/test_knowledge_base.py` | Knowledge base sizes, uniqueness, regex compilation, pattern matching, and safety rule |
| `tests/test_math.py` | Spoken and typed arithmetic, homophone repair, division by zero, and rejected inputs |
| `tests/test_personality.py` | Mode coverage, fallback inheritance to `normal`, and mode voice commands |
| `tests/test_state.py` | Non-repeating shuffle bag and text normalization |
| `tests/test_engine.py` | 36-turn stateful conversation verifying rule precedence and memory |
| `tests/test_server.py` | HTTP page checks, WebSocket Origin rejection, message handling, and streaming logic |
| `tests/test_layout_structure.py` | CSS grid structure and `tests/check_layout.js` invariants |
| `tests/test_package_purity.py` | Ensures `core/` contains no `print()`, `input()`, or `colorama` imports |

### Layout Verification Script (`tests/check_layout.js`)

`tests/check_layout.js` is a browser console verifier that inspects rendered DOM geometry (`window`, `document`).

- **Syntax check (optional, requires Node.js):**
  ```bash
  node --check tests/check_layout.js
  ```
- **Runtime check (in browser):**
  Start the web app (`python -m app`), open `http://127.0.0.1:8000`, paste the contents of `tests/check_layout.js` into the browser DevTools Console, and run `verifyMrWhiteLayout()`, `verifyMrWhiteLayoutWithSamples()`, or `verifyMrWhitePerformance()`.

## Troubleshooting

- **Microphone produces no input:** Verify the input device is unmuted in your OS sound settings and inspect available device indices using `python -m app --list-mics`, then pass `--mic <index>`.
- **`PyAudio` installation fails:** Ensure the system PortAudio library and headers are installed before re-running `python -m pip install -r requirements.txt`.
- **Vosk model not found:** Confirm `models/vosk-model-small-en-us-0.15/am/` exists by re-running `python tools/download_model.py`, or verify `MR_WHITE_MODEL` points to the correct model folder.
- **Speech recognition accuracy:** Speak clearly at normal volume near the microphone. For improved accuracy over the compact model, download `--model lgraph` and set `MR_WHITE_MODEL=vosk-model-en-us-0.22-lgraph`.

## Known Limitations

- Matching is strictly rule-based; utterances outside the defined regular expressions receive a fallback response.
- Session state is stored in memory only and resets on restart (conversation history retains the last 20 entries).
- Output is text-only; text-to-speech synthesis is not implemented.
- All connected browser tabs share a single in-memory session.
- The web server binds to `127.0.0.1` without authentication or TLS and is intended solely for local use.

## Credits & Third-Party Software

- **Offline Speech Recognition:** [Vosk](https://alphacephei.com/vosk/) (`vosk-model-small-en-us-0.15` and `vosk-model-en-us-0.22-lgraph`) by Alpha Cephei.
- **Web Framework:** FastAPI and Uvicorn.
- **Audio Capture:** SpeechRecognition and PyAudio (PortAudio bindings).
