# THEPOINT.md — Complete Guide to the Mr. White Codebase

This document explains **every directory, file, data structure, function, thread, WebSocket message, and UI mechanism** in the Mr. White project so you can study how the system works end to end and explain it clearly in your university report.

---

## 1. Big Picture: What Mr. White Is (and Isn't)

Mr. White is a **model-based reflex conversational agent** built for a *Fundamentals of Artificial Intelligence* course:

- **Speech-to-Text (Perception):** Uses **Vosk** (`vosk-model-small-en-us-0.15`), an offline Kaldi-based speech recognizer running locally on your machine.
- **Conversation & Reasoning (Cognition):** 100% **symbolic, rule-based AI** (ordered regular expressions, text normalization, safe AST arithmetic, shuffle-bag response selection, and explicit session state).
- **No generative AI, no LLM, no cloud API, and no external network requests at runtime.**
- **Primary Deliverable Rule:** [`Mr_White.ipynb`](Mr_White.ipynb) is the graded deliverable and remains **byte-for-byte untouched**. Everything in [`mr_white/`](mr_white/) and [`app/`](app/) wraps and exposes that same agent cleanly as a local web application.

### PEAS Summary (Course Framing)

| PEAS Component | Implementation in Mr. White |
|---|---|
| **Performance measure** | Accurate first-match rule dispatch, non-repetitive in-character replies, safe math & crisis handling, responsive mic stop, crash-free error recovery |
| **Environment** | Human speaking English near a laptop microphone (or typing) — partially observable, sequential, dynamic, noisy |
| **Actuators** | Browser UI (`textContent` replies, theme transitions, audio-reactive orb) in the web app; coloured terminal prints in the notebook |
| **Sensors** | Microphone PCM stream (PipeWire / PyAudio) decoded by offline Vosk, plus typed text fallback over WebSocket |

---

## 2. Folder Structure & File Inventory

```text
mr-white/
├── AGENTS.md                  # Hard project rules (do not edit notebook, 127.0.0.1 only, etc.)
├── Mr_White.ipynb             # Original graded Jupyter notebook (READ-ONLY source of truth)
├── README.md                  # Setup, run command, architecture overview, manual checklist
├── THEPOINT.md                # This comprehensive technical walkthrough
├── requirements.txt           # Original notebook environment dependencies
├── requirements-web.txt       # Web UI + test dependencies (pytest, fastapi, uvicorn, httpx)
│
├── models/
│   ├── vosk-model-small-en-us-0.15/       # Extracted offline English Vosk model (~40 MB)
│   └── vosk-model-small-en-us-0.15.zip    # Original downloaded model archive
│
├── mr_white/                  # Pure Python agent package (no print(), no input(), no colorama)
│   ├── __init__.py            # Public package exports
│   ├── knowledge_base.py      # Static lists/dicts: jokes, sarcasm, facts, hidden eggs, safety rule
│   ├── state.py               # Session memory dict, shuffle-bag pick(), normalize_text()
│   ├── personality.py         # Six personalities, fallback inheritance, mode detection, say()
│   ├── math_engine.py         # Spoken-number converter + AST-whitelisted safe evaluator
│   ├── engine.py              # 19 ordered rules + respond(raw_text) entrypoint
│   └── speech.py              # Vosk loader, ALSA/JACK silencing, 16 kHz streaming + listen()
│
├── app/                       # Local web server & single-page frontend
│   ├── __init__.py            # Package marker
│   ├── __main__.py            # CLI entrypoint (`python3 -m app`, --mic, --list-mics)
│   ├── server.py              # FastAPI + /ws WebSocket + MrWhiteBridge thread controller
│   └── static/
│       └── index.html         # Single-file noir UI (inline CSS + JS, zero external assets)
│
└── tests/                     # Automated pytest suite (61 tests, runs offline with no mic)
    ├── test_checkpoint_3a.py  # Ported Checkpoint 3A smoke tests (50 tests)
    ├── test_checkpoint_3b.py  # Ported Checkpoint 3B 36-turn stateful test
    ├── test_package_purity.py # AST test proving mr_white/ has no print/input/colorama
    └── test_server.py         # HTTP, Origin security, streaming & WebSocket tests (FakeSpeech)
```

---

## 3. End-to-End Runtime Flow

```text
  [Microphone] ──50ms 16kHz PCM──> mr_white/speech.py (stream_listen + KaldiRecognizer)
                                          │
                                          ├── live volume (RMS) ──> {"type": "level", "value": 0..1}
                                          ├── partial words     ──> {"type": "partial", "text": ...}
                                          └── finished phrase   ──> ("ok", text)
                                                                       │
  [Browser UI] <──JSON over ws://127.0.0.1:8000/ws─────────────────────┤
       │                                                               ▼
       └── typed text ─────────────────────────────────> MrWhiteBridge (session_lock)
                                                                       │
                                                                       ▼
                                                        mr_white/engine.py: respond(text)
                                                          1. normalize_text(raw)
                                                          2. scan RULES in priority order
                                                          3. say(category) -> pick() shuffle bag
                                                          4. update session turns & history
                                                                       │
                                                                       ▼
  [Browser UI] <── {"type": "reply", "text", "rule", "mode"} ──────────┘
       │            {"type": "session", ...}
       ▼
  app/static/index.html:
   - updates "last rule" & CSS data-mode theme
   - renders plain calm card if rule === "crisis"
   - otherwise types out reply using textContent (preserving \n)
```

---

## 4. Deep Dive: The `mr_white/` Package

Every module in `mr_white/` was extracted from `Mr_White.ipynb` with one strict rule enforced by `tests/test_package_purity.py`: **zero `print()`, zero `input()`, and zero `colorama` imports**, so the agent returns strings and tuples cleanly to any caller (notebook, web server, or test suite).

### 4.1 `mr_white/knowledge_base.py` (246 lines)
Holds static knowledge separated from decision logic:
- **`JOKES`** (24 strings), **`SARCASM`** (22 strings), **`FACTS`** (24 strings).
- **`EASTER_EGGS`** (19 entries): each dictionary has `name`, `pattern` (regex tested against normalized text), `responses` (list of templates), and optional `action` (special engine behaviors). *(Per `AGENTS.md` Rule #8, individual trigger phrases and hidden interactions are intentionally not listed in documentation.)*
- **`CRISIS_PATTERN`** and **`CRISIS_RESPONSE`**: high-priority safety regex and calm, supportive plain-text message checked before any other rule.

### 4.2 `mr_white/state.py` (66 lines)
Manages Mr. White's internal memory (`MAX_HISTORY = 20`) and preprocessing:
- **`new_session()`** creates the state dictionary:
  - `name`: remembered user name (`None` initially)
  - `mode`: active personality (`"normal"` initially)
  - `mode_history`: list of modes visited
  - `history`: rolling list of `(speaker, text)` tuples capped to `MAX_HISTORY`
  - `decks` & `last_pick`: per-pool shuffle bags (see `pick()`)
  - `turns`, `jokes_told`, `facts_told`: integer counters
  - `last_topic`, `prev_topic`: tracks `"joke"` / `"fact"` across turns so `"another one"` repeats the right category
  - `running`: boolean used to stop voice loops on farewell
- **`reset_session()`** uses `session.clear()` followed by `session.update(new_session())`. Modifying the dictionary **in place** is important because modules that imported `session` keep pointing to the same dictionary object.
- **`remember(speaker, text, state=None)`** appends `(speaker, text)` and trims older entries with `del state["history"][:-MAX_HISTORY]`.
- **`pick(key, pool, state=None)`** implements a **shuffle bag**:
  1. Looks up `state["decks"][key]`.
  2. If empty or missing, copies `pool`, calls `random.shuffle(deck)`, and checks if `deck[-1]` (the next item to `.pop()`) equals `last_pick[key]`. If so, it swaps `deck[0]` and `deck[-1]`.
  3. Pops from the end (`deck.pop()`), ensuring every response is used once before reshuffling and the same line never repeats back-to-back across refills.
- **`normalize_text(text)`** prepares spoken/typed text for regex matching:
  1. Lowercases and strips whitespace.
  2. Strips straight/curly apostrophes (`what's` -> `whats`).
  3. Turns letter-hyphen-letter into a space (`self-destruct` -> `self destruct`).
  4. Drops sentence periods while keeping decimal points inside numbers (`3.5` stays `3.5`).
  5. Replaces other non-math punctuation with spaces (explicitly keeping `+ - * / ( ) .`) and collapses whitespace.

### 4.3 `mr_white/personality.py` (376 lines)
Implements the 6 personalities and voice mode switching:
- **`MODES`**: `["normal", "sarcastic", "mysterious", "philosophical", "serious", "secret"]`.
- **`PERSONALITIES`**: nested dict `PERSONALITIES[mode][category] -> list[str]`.
  - **Fallback inheritance:** `say(category, state=None, **values)` checks `if category in PERSONALITIES[mode]`; otherwise it falls back to `"normal"`.
  - Emotional categories (`sad`, `happy`, `angry`, `tired`, `stressed`, `bored`, `lonely`) live **only** in `"normal"`, guaranteeing Mr. White stays kind about feelings even when set to `"sarcastic"`.
- **`_SafeDict`**: `dict` subclass whose `__missing__` returns `"{key}"` so `template.format_map(_SafeDict(values))` never raises `KeyError`.
- **`MODE_COMMANDS`** & **`detect_mode_command(normalized_text)`**: regex-to-mode table for voice/text switching between the standard modes.
- **`set_mode(mode, state=None)`**: validates `mode in PERSONALITIES`, updates `state["mode"]`, and appends to `state["mode_history"]`.

### 4.4 `mr_white/math_engine.py` (171 lines)
Converts spoken English arithmetic into safely evaluated results in three stages without `eval()`:
1. **`normalize_math_text(text)`**:
   - Converts Unicode `× ÷ −` to `* / -` and hyphenated number words (`twenty-five` -> `twenty five`).
   - Replaces operator phrases (`OPERATOR_PHRASES`: `multiplied by`, `divided by`, `times`, `plus`, `minus`/`negative`, `over`; longest phrases first).
   - **Context-aware homophone repair:** `HOMOPHONES = {"to": "2", "too": "2", "for": "4", "won": "1", "ate": "8"}` only converts those words when adjacent to `+ - * /` so `"I want to know"` is untouched while `"to plus to"` becomes `"2 + 2"`.
   - Calls **`words_to_numbers(text)`** to convert runs like `"three thousand two hundred fifty"` or `"two point five"` into `"3250"` and `"2.5"`.
   - Handles `"5 x 3"` -> `"5 * 3"` and strips leading zeros on integers (`"05"` -> `"5"`).
2. **Expression Extraction (`solve_math`)**:
   - Extracts candidate slices of `[\d.+\-*/() ]+` containing at least one operator and one number, preferring slices with 2+ numbers (rejecting lone `"-1"` as not a math question).
   - Caps expression length (`MAX_EXPRESSION_LENGTH = 80`) and parses via `ast.parse(expression, mode="eval")`.
3. **AST Whitelisting (`_eval_node`)**:
   - Walks the AST accepting **only** `ast.Expression`, numeric `ast.Constant` (`type(v) in (int, float)` — excluding `bool`), binary ops `+ - * /`, and unary `+ -`. Anything else (e.g., `**`, function calls like `__import__(...)`) raises `ValueError`.
   - Returns `(status, payload)` where `status` is `"none"`, `"ok"` (`(pretty_expr, result_str)`), `"zero"`, or `"invalid"`.

### 4.5 `mr_white/engine.py` (388 lines)
Connects preprocessing, ordered rules, personality, and session history:
- **`RULES`** (first match wins, top-to-bottom priority):
  1. `crisis` (`rule_crisis`) — checked first in every mode
  2. `farewell` (`rule_farewell`) — sets `state["running"] = False`; uses `strip_wake` + `word_count(core) <= 7` or exact `EXIT_PATTERN.fullmatch(core)` so `"which way to the exit door"` does not exit
  3. `mode_switch` (`rule_mode_switch`)
  4. `easter_egg` (`rule_easter_egg`) — runs before generic greetings so specific hidden phrases beat a plain greeting match
  5. `name_store` (`rule_name_store`) — explicit phrases only (`my name is...`, `call me...`, excluding `NOT_NAMES` like `"tired"` or `"sorry"`)
  6. `name_recall` (`rule_name_recall`)
  7. `session_memory` (`rule_session_memory`) — current mode, last thing you said, repeat last reply, turn count
  8. `math` (`rule_math`) — passes `raw` text to `solve_math` so symbols like `×` and `÷` are preserved
  9. `time_date` (`rule_time_date`)
  10. `roast` (`rule_roast`)
  11. `more` (`rule_more`) — checks `state["prev_topic"]` so `"another one"` repeats a joke or fact
  12. `joke` (`rule_joke`)
  13. `fact` (`rule_fact`)
  14. `about_me` (`rule_about_me`)
  15. `help` (`rule_help`)
  16. `how_are_you` (`rule_how_are_you`)
  17. `emotion` (`rule_emotion`) — uses negative lookahead `_AFTER = r"\b(?!\s+(?:at|with|for|in)\b)"` so `"I am good at math"` is not misread as `"happy"`
  18. `thanks` (`rule_thanks`)
  19. `greeting` (`rule_greeting`) — last on purpose, guarded by `word_count(core) <= 6`
- **`respond(raw_text, state=None)`**:
  - Strips `raw_text`, normalizes it, returns `("empty", ...)` without incrementing turns if blank.
  - Rotates `prev_topic = last_topic; last_topic = None`.
  - Runs `RULES` until the first non-`None` reply (else `say("fallback", state, text=raw)`).
  - Increments `state["turns"]`, records both `"you"` and `"mr_white"` lines via `remember()`, and returns `(rule_name, reply)`.
- **`IGNORED_UTTERANCES`**: `{"the", "a", "uh", "um", "huh", "hmm", "oh", "ah", "mm"}` — typical Vosk noise guesses skipped by the voice loop.

### 4.6 `mr_white/speech.py` (276 lines)
Handles offline speech recognition and microphone capture:
- **Noisy C-library suppression:** sets `JACK_NO_START_SERVER=1`, installs an empty ALSA error callback (`_silence_alsa_warnings()`), and provides `QuietMicrophone` (`quiet_c_stderr()` temporarily redirects fd `2` to `/dev/null` during PortAudio device probing).
- **`default_model_dir()`**: returns `models/vosk-model-small-en-us-0.15` (fast real-time `0.14x` RTF on this CPU), or `MR_WHITE_MODEL` if explicitly overridden.
- **`open_microphone()` & `_supports_sample_rate(16000)`**: checks via PyAudio if the selected input device supports `16000 Hz` mono directly (which PipeWire's resampler supports cleanly), opening with `chunk_size = 800` (50 ms frames). Falls back to device default rate if needed.
- **`stream_listen(source, stop_event, on_chunk, on_hearing, on_listening)`** *(used by the web backend)*:
  - Creates a `KaldiRecognizer(vosk_model, 16000)` and continuously reads 50 ms chunks (`stop_event` is checked every chunk for instant Stop).
  - Resamples with stateful `audioop.ratecv(..., ratecv_state)` if hardware rate != 16 kHz.
  - Buffers into `>= 1600` byte frames (`50 ms` @ 16 kHz) and calls `vosk_rec.AcceptWaveform(frame)`:
    - On final endpoint (`True`), yields `("ok", text)` if non-empty, or calls `on_listening()`.
    - While waiting (`False`), queries `PartialResult()` every 4th frame (~200 ms) and passes new partial text to `on_hearing(partial)`.
  - Avoids `SpeechRecognition`'s 1-second startup calibration blackout and threshold clipping.
- **`listen(source, timeout, phrase_time_limit)` / `calibrate()` / `transcribe()`**: kept intact for non-streaming / fallback callers (`phrase_threshold = 0.15`, `dynamic_energy_threshold = False`, `calibrate` clamped to `[80.0, 600.0]`).
- **`audio_levels(raw_bytes)`**: pure in-memory helper returning `(peak, rms)` using `array("h")`.

### 4.7 `mr_white/__init__.py` (63 lines)
Re-exports key constants and functions (`respond`, `session`, `reset_session`, `solve_math`, `MODES`, `PERSONALITIES`, `JOKES`, `FACTS`, `EASTER_EGGS`, `CRISIS_RESPONSE`, etc.).

---

## 5. Deep Dive: The `app/` Local Web Backend

### 5.1 `app/__main__.py` (33 lines)
- Parses optional `--mic <index>` and `--list-mics`.
- Sets `speech.MIC_INDEX` if `--mic` is given.
- Hardcodes `HOST = "127.0.0.1"`, `PORT = 8000` (no `--host` option exists, enforcing `AGENTS.md` Rule #4) and runs `uvicorn.run(app, host=HOST, port=PORT, log_level="warning")`.

### 5.2 `app/server.py` (381 lines)
Connects FastAPI's async WebSocket event loop with Mr. White's synchronous engine and blocking PyAudio microphone loop.

#### Security Boundaries
- **`is_local_origin(websocket)`**: rejects WebSocket handshakes with close code `1008` if an `Origin` header has a host outside `{"127.0.0.1", "localhost", "::1"}` (preventing external websites from opening a local socket), or if the remote IP is non-local.

#### Concurrency & Threading (`MrWhiteBridge`)
Because typed input arrives on FastAPI's event loop (`asyncio.to_thread`) while voice input runs on a background `threading.Thread`, three mechanisms prevent races:
1. **`self.session_lock = threading.Lock()`**: serializes every read/write to `engine.session` (`respond()`, `set_mode()`, `reset_session()`, `session["running"]`).
2. **Single-writer `asyncio.Queue` per client (`self.queues`)**:
   - Background threads never call `await websocket.send_json(...)` directly.
   - Instead, `send_event(event)` uses `loop.call_soon_threadsafe(_push)` to place events into each client's `asyncio.Queue(maxsize=256)`.
   - Each WebSocket runs one `_sender()` coroutine reading sequentially from its queue, guaranteeing strict FIFO ordering and zero concurrent WebSocket writes.
   - If a client queue backs up (`q.qsize() >= 32`), extra `"level"` events are dropped so meter updates never crowd out `"reply"` or `"status"` events.
3. **Clean Voice Lifecycle (`start()`, `stop()`, `_listen_loop()`)**:
   - `start()` acquires `session_lock`, sets `session["running"] = True`, clears `stop_event`, and starts `_listen_loop` in a daemon thread (joining any previously stopping thread first).
   - `stop()` sets `stop_event` and calls `voice_thread.join(timeout=3.0)`, ensuring the thread exits its `with mic as source:` context manager and **closes the microphone stream** before returning.
   - `_listen_loop()` prefers `_run_streaming(source)` (calling `speech.stream_listen`) and falls back to `_run_polling(source)` (wrapping `source.stream` in `StreamTap` + calling `speech.listen`) for non-Vosk backends or test stubs. Both share `_handle_speech_result()`, stopping cleanly on farewell (`session["running"] == False`) or after `MAX_MIC_ERRORS = 3` consecutive errors while keeping typed mode alive.
   - Audio chunks are processed strictly in memory via `_emit_level()` (`normalize_level(rms, threshold)` throttled to `LEVEL_INTERVAL = 0.055s`, ~18 Hz) and **never written to disk or logged**.

#### WebSocket Protocol (`/ws`)

**Client → Server JSON commands:**

| `type` | Payload | Server Action |
|---|---|---|
| `"start"` | — | `ctrl.start()` — sets `session["running"] = True`, loads model, opens mic, begins streaming |
| `"stop"` | — | `ctrl.stop()` — sets `stop_event`, joins voice thread, releases microphone |
| `"text"` | `{"text": "..."}` | `ctrl.handle_text(text)` — runs `respond()` under `session_lock` |
| `"set_mode"` | `{"mode": "..."}` | `ctrl.set_mode(mode)` — switches personality if valid |
| `"reset_memory"` | — | `ctrl.reset_memory()` — calls `reset_session()` and broadcasts state |

**Server → Client JSON events:**

| `type` | Fields | Purpose |
|---|---|---|
| `"status"` | `state` (`idle` \| `listening` \| `hearing` \| `processing`) | Drives orb state label and Start/Stop button |
| `"level"` | `value` (`0.0` .. `1.0`) | Drives orb radius & waveform ripples at ~18 Hz |
| `"partial"` | `text` | Live in-progress Vosk preview while speaking |
| `"heard"` | `text` | Final recognized phrase (or typed line) appended as `YOU` |
| `"reply"` | `text`, `rule`, `mode` | Agent reply, matched rule badge, and active mode |
| `"session"` | `name`, `mode`, `turns`, `jokes_told`, `facts_told` | Syncs UI mode indicator after switches/resets |
| `"error"` | `message` | Displays non-fatal mic/command errors in the UI banner |

#### Testability (`create_app(bridge=None)`)
`create_app` accepts an optional `MrWhiteBridge` instance so automated tests can inject a `FakeSpeech` stub instead of opening real PyAudio hardware or loading the Vosk C++ model.

---

## 6. Deep Dive: `app/static/index.html` (583 lines)

A single self-contained HTML file with inline `<style>` and `<script>` — **zero build tools, zero CDN links, zero external fonts, and zero external requests**.

1. **CSS-Variable Personality Themes (`body[data-mode="..."]`)**:
   - Six theme selectors (`normal`, `sarcastic`, `mysterious`, `philosophical`, `serious`, `secret`) redefine `--bg`, `--panel`, `--accent`, and `--accent-rgb` with smooth CSS transitions.
   - `prefers-reduced-motion: reduce` collapses animations and transitions to `0.01ms`.
2. **Audio-Reactive Orb (`drawOrb`)**:
   - Uses `requestAnimationFrame` on `<canvas id="orb">`.
   - Smooths bursty 18 Hz `micLevel` updates into 60 fps motion (`smoothLevel += (micLevel - smoothLevel) * 0.25`).
   - Draws a radial gradient glow (`accentRgb()`) and an 80-point polar ring combining gentle breathing (`Math.sin(t * 1.5)`), `micLevel` radius expansion, and sine-wave ripples (`Math.sin(a * 6 + t * 5)`). Motion flattens when `reducedMotion.matches` or `currentMode === "serious"`.
3. **Safe DOM Rendering (`textContent` only)**:
   - `addMessage()` creates DOM nodes with `document.createElement` and inserts all user and agent text exclusively with `.textContent` (never `innerHTML`), preventing XSS/HTML injection even if typed or spoken text contains `<` or `>`.
   - Transcript containers preserve intentional `\n` line breaks using CSS `white-space: pre-wrap`.
   - Resetting clears nodes via `logEl.replaceChildren()`.
4. **Typewriter Effect & Crisis Safety Rule**:
   - Normal replies reveal progressively with `setTimeout(..., 16)` while the orb displays `REPLYING`.
   - When `msg.rule === "crisis"`:
     - Toggles `crisis-plain` on `<body>` (suppressing secret flicker and tinted orb colors).
     - Applies `.line-white.crisis` (neutral grey/white surface, system sans-serif font, `animation: none`, `transition: none`).
     - Passes `typewriter = false` so the supportive response appears calmly, plainly, and immediately.
5. **WebSocket Reconnect**:
   - Connects dynamically to `ws://${location.host}/ws` (or `wss:` under HTTPS) and retries after `1500 ms` on disconnect.

---

## 7. Deep Dive: The `tests/` Suite (61 Passing Tests)

| File | Scope | How It Works |
|---|---|---|
| [`tests/test_checkpoint_3a.py`](tests/test_checkpoint_3a.py) | 50 unit tests | Verifies KB minimums & regex compilation, 300-draw shuffle-bag non-repetition, `normalize_text`, fallback across all 6 modes, mode commands, hidden-rule regex matching, crisis safety positives/negatives, and all 25 math cases. |
| [`tests/test_checkpoint_3b.py`](tests/test_checkpoint_3b.py) | 1 stateful 36-turn integration test | Runs a full 36-utterance conversation through `respond()` checking priority (`easter_egg` over `greeting`), word boundaries (`think` ignoring `hi`), memory (`name`, `another one`, `say that again`), mode switches, crisis, empty input, length-guarded exit, and `MAX_HISTORY`. |
| [`tests/test_package_purity.py`](tests/test_package_purity.py) | 1 static AST audit | Parses every `.py` file in `mr_white/` via `ast.parse` and asserts there are no `print()` calls, `input()` calls, or `colorama` imports. |
| [`tests/test_server.py`](tests/test_server.py) | 9 backend & streaming tests | Uses Starlette `TestClient` + `FakeSpeech` (synthetic PCM sine stream `_FakeStream`, no hardware/model needed) to test: single-HTML page & zero `innerHTML`/CDN links, rejecting external `Origin` headers (`1008`), typed text + mode + reset flows, `start` setting `session["running"] = True`, `stop` closing the stream, resilient typed fallback when mic fails, `stream_listen` 48 kHz->16 kHz resampling with monkeypatched `KaldiRecognizer`, and `MrWhiteBridge` streaming start/stop. |

---

## 8. Key Commands Reference

```bash
# 1. Start the local web UI (binds to 127.0.0.1:8000)
.venv/bin/python3 -m app

# 2. List input audio devices and run with a specific microphone index
.venv/bin/python3 -m app --list-mics
.venv/bin/python3 -m app --mic 0

# 3. Run the entire offline automated test suite (61 tests)
.venv/bin/python3 -m pytest -v

# 4. Verify the graded notebook deliverable is completely untouched
git diff b934b03..HEAD -- Mr_White.ipynb
```
