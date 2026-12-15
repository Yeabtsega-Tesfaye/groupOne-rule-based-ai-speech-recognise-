"""FastAPI backend and WebSocket controller for Mr. White (binds to 127.0.0.1 only)."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
import math
from pathlib import Path
import threading
import time
from typing import Any
from urllib.parse import urlparse

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from mr_white import engine, personality, speech

STATIC_DIR = Path(__file__).resolve().parent / "static"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
LISTEN_TIMEOUT_UI = 1.5
MAX_CONSECUTIVE_ERRORS = 3
LEVEL_EMIT_INTERVAL = 0.055  # ~18 Hz


def _compute_normalized_level(rms: float, threshold: float | None) -> float:
    """Map raw 16-bit PCM RMS into a smooth 0..1 level for the UI orb."""
    if rms <= 20.0:
        return 0.0
    baseline = max(float(threshold or 300.0), 100.0)
    scale = max(baseline * 4.0, 2500.0)
    ratio = max(0.0, rms - 20.0) / scale
    return round(min(1.0, math.sqrt(ratio)), 3)


class _TappingStream:
    """Wrap a microphone stream to compute in-memory levels without opening a second stream."""

    def __init__(self, inner: Any, recognizer: Any, on_chunk: Any) -> None:
        self._inner = inner
        self._recognizer = recognizer
        self._on_chunk = on_chunk

    def read(self, size: int) -> bytes:
        data = self._inner.read(size)
        if data:
            threshold = getattr(self._recognizer, "energy_threshold", None)
            self._on_chunk(data, threshold)
        return data

    def close(self) -> None:
        self._inner.close()


def _is_allowed_websocket(websocket: WebSocket) -> bool:
    """Verify WebSocket Origin (and client host) stay strictly local."""
    origin = websocket.headers.get("origin")
    if origin is not None:
        parsed = urlparse(origin)
        if parsed.scheme not in {"http", "https"}:
            return False
        if parsed.hostname not in LOCAL_HOSTS:
            return False

    client = websocket.client
    if client is not None and client.host not in LOCAL_HOSTS and client.host != "testclient":
        return False
    return True


class AgentController:
    """Coordinates Mr. White's shared session, WebSocket subscribers, and voice thread."""

    def __init__(
        self,
        speech_backend: Any = speech,
        engine_backend: Any = engine,
        personality_backend: Any = personality,
        listen_timeout: float = LISTEN_TIMEOUT_UI,
    ) -> None:
        self._speech = speech_backend
        self._engine = engine_backend
        self._personality = personality_backend
        self._listen_timeout = listen_timeout

        self._session_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._voice_thread: threading.Thread | None = None
        self._generation = 0

        self._loop: asyncio.AbstractEventLoop | None = None
        self._clients: dict[WebSocket, asyncio.Queue[dict[str, Any]]] = {}

        self._status = "idle"
        self._model_loaded = getattr(self._speech, "vosk_model", None) is not None
        self._mic_connected = False
        self._threshold: float | None = None

        self._last_level_emit = 0.0
        self._in_listen_wait = False
        self._hearing_active = False

    def set_loop(self, loop: asyncio.AbstractEventLoop | None) -> None:
        with self._state_lock:
            self._loop = loop

    def _session_snapshot_locked(self) -> dict[str, Any]:
        s = self._engine.session
        return {
            "type": "session",
            "name": s["name"],
            "mode": s["mode"],
            "turns": s["turns"],
            "jokes_told": s["jokes_told"],
            "facts_told": s["facts_told"],
            "history": [list(entry) for entry in s["history"]],
        }

    def get_session_snapshot(self) -> dict[str, Any]:
        with self._session_lock:
            return self._session_snapshot_locked()

    def get_system_snapshot(self) -> dict[str, Any]:
        with self._state_lock:
            return {
                "type": "system",
                "model_loaded": self._model_loaded,
                "mic_connected": self._mic_connected,
                "threshold": self._threshold,
            }

    def get_status_snapshot(self) -> dict[str, Any]:
        with self._state_lock:
            return {"type": "status", "state": self._status}

    def is_listening(self) -> bool:
        with self._state_lock:
            return (
                self._voice_thread is not None
                and self._voice_thread.is_alive()
                and not self._stop_event.is_set()
            )

    def _enqueue_for_client(self, queue: asyncio.Queue[dict[str, Any]], event: dict[str, Any]) -> None:
        # Leave headroom for non-level events so bursts of mic meter data never crowd out replies.
        if event.get("type") == "level" and queue.qsize() >= 32:
            return
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            pass

    def _broadcast(self, event: dict[str, Any]) -> None:
        with self._state_lock:
            if event.get("type") == "status":
                self._status = event["state"]
            loop = self._loop
            queues = list(self._clients.values())

        if not queues:
            return

        if loop is not None and not loop.is_closed():
            try:
                running_loop = asyncio.get_running_loop()
            except RuntimeError:
                running_loop = None

            if running_loop is loop:
                for q in queues:
                    self._enqueue_for_client(q, event)
            else:
                def _deliver() -> None:
                    for q in queues:
                        self._enqueue_for_client(q, event)

                try:
                    loop.call_soon_threadsafe(_deliver)
                except RuntimeError:
                    pass

    def register_client(self, websocket: WebSocket) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=256)
        initial_events = [
            self.get_system_snapshot(),
            self.get_status_snapshot(),
            self.get_session_snapshot(),
        ]
        for event in initial_events:
            queue.put_nowait(event)
        with self._state_lock:
            if self._loop is None:
                self._loop = asyncio.get_running_loop()
            self._clients[websocket] = queue
        return queue

    def unregister_client(self, websocket: WebSocket) -> None:
        with self._state_lock:
            self._clients.pop(websocket, None)

    def _emit_system(
        self,
        *,
        model_loaded: bool | None = None,
        mic_connected: bool | None = None,
        threshold: float | None = None,
        clear_threshold: bool = False,
    ) -> None:
        with self._state_lock:
            if model_loaded is not None:
                self._model_loaded = model_loaded
            if mic_connected is not None:
                self._mic_connected = mic_connected
            if clear_threshold:
                self._threshold = None
            elif threshold is not None:
                self._threshold = round(float(threshold), 1)
            event = {
                "type": "system",
                "model_loaded": self._model_loaded,
                "mic_connected": self._mic_connected,
                "threshold": self._threshold,
            }
        self._broadcast(event)

    def _on_audio_chunk(self, raw_bytes: bytes, threshold: float | None) -> None:
        _peak, rms = self._speech.audio_levels(raw_bytes)
        now = time.monotonic()
        if now - self._last_level_emit >= LEVEL_EMIT_INTERVAL:
            self._last_level_emit = now
            self._broadcast({"type": "level", "value": _compute_normalized_level(rms, threshold)})

        if self._in_listen_wait and not self._hearing_active and threshold is not None and rms > float(threshold):
            self._hearing_active = True
            self._broadcast({"type": "status", "state": "hearing"})

    def _process_utterance(self, raw_text: str, source: str) -> bool:
        """Run one utterance through the engine under session_lock. Returns session['running']."""
        self._broadcast({"type": "status", "state": "processing"})
        if source == "voice":
            self._broadcast({"type": "pipeline", "stage": "vosk", "source": source})
        self._broadcast({"type": "heard", "text": raw_text})

        with self._session_lock:
            self._broadcast({"type": "pipeline", "stage": "normalise", "source": source})
            self._broadcast({"type": "pipeline", "stage": "rules", "source": source})
            rule, reply = self._engine.respond(raw_text)
            mode = self._engine.session["mode"]
            still_running = bool(self._engine.session["running"])
            snapshot = self._session_snapshot_locked()

        self._broadcast({"type": "pipeline", "stage": "personality", "source": source})
        self._broadcast({"type": "pipeline", "stage": "output", "source": source})
        self._broadcast({"type": "reply", "text": reply, "rule": rule, "mode": mode})
        self._broadcast(snapshot)
        return still_running

    def start_listening(self) -> None:
        with self._state_lock:
            if (
                self._voice_thread is not None
                and self._voice_thread.is_alive()
                and not self._stop_event.is_set()
            ):
                return
            prev_thread = self._voice_thread
            self._generation += 1
            gen = self._generation
            self._stop_event.clear()
            thread = threading.Thread(
                target=self._voice_worker,
                args=(gen, prev_thread),
                name="mr-white-voice",
                daemon=True,
            )
            self._voice_thread = thread
        thread.start()

    def stop_listening(self, *, wait: bool = False, timeout: float = 3.0) -> None:
        self._stop_event.set()
        with self._state_lock:
            thread = self._voice_thread
        if wait and thread is not None and thread.is_alive():
            thread.join(timeout=timeout)

    def handle_text(self, raw_text: str) -> None:
        still_running = self._process_utterance(raw_text, source="text")
        listening = self.is_listening()
        if not still_running and listening:
            self.stop_listening()
            return
        if not still_running and not listening:
            # Typed-mode farewell leaves typed chat usable without auto-closing UI
            with self._session_lock:
                self._engine.session["running"] = True
        next_state = "listening" if self.is_listening() else "idle"
        next_stage = "microphone" if next_state == "listening" else "idle"
        self._broadcast({"type": "pipeline", "stage": next_stage, "source": "text"})
        self._broadcast({"type": "status", "state": next_state})

    def reset_memory(self) -> None:
        with self._session_lock:
            self._engine.reset_session()
            snapshot = self._session_snapshot_locked()
        self._broadcast(snapshot)
        stage = "microphone" if self.is_listening() else "idle"
        self._broadcast({"type": "pipeline", "stage": stage, "source": "system"})

    def set_mode(self, mode: str) -> None:
        if mode not in self._personality.MODES:
            self._broadcast({"type": "error", "message": f"Unknown mode: {mode}"})
            return
        with self._session_lock:
            self._personality.set_mode(mode)
            snapshot = self._session_snapshot_locked()
        self._broadcast(snapshot)

    def _voice_worker(self, gen: int, prev_thread: threading.Thread | None) -> None:
        if prev_thread is not None and prev_thread.is_alive():
            prev_thread.join(timeout=3.0)

        with self._state_lock:
            if gen != self._generation or self._stop_event.is_set():
                return

        with self._session_lock:
            self._engine.session["running"] = True

        try:
            if getattr(self._speech, "SPEECH_BACKEND", "vosk") == "vosk":
                self._speech.load_vosk_model()
                self._emit_system(model_loaded=True)
            mic = self._speech.open_microphone()
        except Exception as exc:
            self._emit_system(
                model_loaded=getattr(self._speech, "vosk_model", None) is not None,
                mic_connected=False,
                clear_threshold=True,
            )
            self._broadcast({"type": "error", "message": str(exc)})
            self._broadcast({"type": "status", "state": "idle"})
            self._broadcast({"type": "pipeline", "stage": "idle", "source": "voice"})
            return

        consecutive_errors = 0
        try:
            with mic as source:
                if getattr(source, "stream", None) is None:
                    raise RuntimeError(
                        "Could not open the microphone stream. Typed mode remains available."
                    )

                source.stream = _TappingStream(
                    source.stream,
                    self._speech.recognizer,
                    self._on_audio_chunk,
                )
                threshold = self._speech.calibrate(source)
                self._emit_system(
                    model_loaded=getattr(self._speech, "vosk_model", None) is not None,
                    mic_connected=True,
                    threshold=threshold,
                )

                while not self._stop_event.is_set():
                    with self._session_lock:
                        if not self._engine.session["running"]:
                            break

                    self._hearing_active = False
                    self._in_listen_wait = True
                    self._broadcast({"type": "status", "state": "listening"})
                    self._broadcast({"type": "pipeline", "stage": "microphone", "source": "voice"})

                    try:
                        status, payload = self._speech.listen(source, timeout=self._listen_timeout)
                    finally:
                        self._in_listen_wait = False
                        self._hearing_active = False

                    if self._stop_event.is_set():
                        break

                    if status == "silence":
                        continue

                    if status == "ok":
                        normalized = self._engine.normalize_text(payload)
                        if normalized and normalized not in self._engine.IGNORED_UTTERANCES:
                            consecutive_errors = 0
                            display_text = payload[:1].upper() + payload[1:]
                            still_running = self._process_utterance(display_text, source="voice")
                            if not still_running:
                                self._stop_event.set()
                                break
                        else:
                            consecutive_errors = 0
                    elif status == "unclear":
                        consecutive_errors = 0
                    else:
                        consecutive_errors += 1
                        detail = payload or ""
                        base = self._speech.STATUS_TEXT.get(status, "Listening error.")
                        message = f"{base} ({detail})" if detail else base
                        self._broadcast({"type": "error", "message": message})
                        if consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                            self._broadcast(
                                {
                                    "type": "error",
                                    "message": "Microphone stopped after repeated errors. Typed mode remains available.",
                                }
                            )
                            break
        except Exception as exc:
            self._broadcast({"type": "error", "message": f"Microphone stream failed: {exc}"})
        finally:
            self._in_listen_wait = False
            self._hearing_active = False
            self._broadcast({"type": "level", "value": 0.0})
            self._emit_system(mic_connected=False, clear_threshold=True)
            self._broadcast({"type": "pipeline", "stage": "idle", "source": "voice"})
            self._broadcast({"type": "status", "state": "idle"})


class _SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Enforce zero-external-request CSP and safe framing headers."""

    async def dispatch(self, request: Any, call_next: Any) -> Any:
        response = await call_next(request)
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; font-src 'self'; "
            "connect-src 'self' ws://127.0.0.1:* ws://localhost:*; "
            "object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
        )
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response


def create_app(controller: AgentController | None = None) -> FastAPI:
    """Build the FastAPI application with optional injected AgentController for testing."""
    ctrl = controller or AgentController()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        ctrl.set_loop(asyncio.get_running_loop())
        try:
            yield
        finally:
            ctrl.stop_listening(wait=True, timeout=3.0)
            ctrl.set_loop(None)

    fastapi_app = FastAPI(title="Mr. White", lifespan=lifespan)
    fastapi_app.add_middleware(_SecurityHeadersMiddleware)
    fastapi_app.state.controller = ctrl

    @fastapi_app.get("/health")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    @fastapi_app.get("/")
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @fastapi_app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket) -> None:
        if not _is_allowed_websocket(websocket):
            await websocket.close(code=1008, reason="Forbidden origin")
            return

        await websocket.accept()
        queue = ctrl.register_client(websocket)

        async def _sender() -> None:
            while True:
                event = await queue.get()
                await websocket.send_json(event)

        sender_task = asyncio.create_task(_sender())
        try:
            while True:
                msg = await websocket.receive_json()
                if not isinstance(msg, dict):
                    await websocket.send_json({"type": "error", "message": "Invalid message format."})
                    continue

                msg_type = msg.get("type")
                if msg_type == "start":
                    ctrl.start_listening()
                elif msg_type == "stop":
                    ctrl.stop_listening()
                elif msg_type == "text":
                    raw_text = msg.get("text", "")
                    if not isinstance(raw_text, str):
                        await websocket.send_json({"type": "error", "message": "Text must be a string."})
                        continue
                    await asyncio.to_thread(ctrl.handle_text, raw_text)
                elif msg_type == "reset_memory":
                    await asyncio.to_thread(ctrl.reset_memory)
                elif msg_type == "set_mode":
                    mode = msg.get("mode", "")
                    await asyncio.to_thread(ctrl.set_mode, mode)
                else:
                    await websocket.send_json(
                        {"type": "error", "message": f"Unknown message type: {msg_type!r}"}
                    )
        except WebSocketDisconnect:
            pass
        finally:
            ctrl.unregister_client(websocket)
            sender_task.cancel()
            try:
                await sender_task
            except asyncio.CancelledError:
                pass

    fastapi_app.mount("/static", StaticFiles(directory=STATIC_DIR, check_dir=False), name="static")

    return fastapi_app


app = create_app()
