# Mr. White: agent rules

## Project
Mr. White is a rule-based, voice-controlled conversational agent for a university
Fundamentals of AI course. Python 3.13 on Debian 13, virtualenv in `.venv`.
Speech-to-text is Vosk (offline). There is NO generative AI, NO LLM, NO cloud AI
service anywhere. Never add one, and never suggest one.

## Hard rules
1. NEVER modify `Mr_White.ipynb`. It is the graded deliverable. Read it, never write it.
2. Never change the engine's behaviour (rules, rule order, responses, math). If you
   think something is a bug, report it and wait; do not "fix" it silently.
3. No network calls at runtime: no CDN scripts, no remote fonts, no analytics, no
   remote images. Everything the UI needs is served locally.
4. The web server binds to 127.0.0.1 only. Never 0.0.0.0. Check WebSocket Origin.
5. Never save audio to disk or log what the microphone hears beyond the recognised text.
6. Ask before installing any dependency. Prefer the standard library.
7. The crisis rule (rule name "crisis") must render calmly and plainly in the UI:
   no theme change, no glitch effects, no jokes, no animation on that message.
8. Do not list or reveal the Easter eggs anywhere in the UI or docs. They are meant
   to be discovered.

## Working style
- Start in plan mode. Show me the plan and wait for approval before writing code.
- Work in small steps; after each step run the tests and report results.
- One git commit per step with a clear message.
- Run commands with `python3` (never `python`); activate `.venv` first.
- If something is unclear, ask one precise question instead of guessing.