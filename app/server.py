"""Small FastAPI + WebSocket server for Mr. White (binds to 127.0.0.1 only)."""

import asyncio
from contextlib import asynccontextmanager
import math
from pathlib import Path
import threading
import time
from urllib.parse import urlparse

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

from mr_white import engine, personality, speech

INDEX_FILE = Path(__file__).resolve().parent / "static" / "index.html"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
LISTEN_TIMEOUT_UI = 1.5       # short timeout so Stop returns promptly
LEVEL_INTERVAL = 0.055          # emit ~18 mic level updates per second
MAX_MIC_ERRORS = 3


def normalize_level(rms, threshold):
    """Scale raw microphone RMS energy into a smooth 0..1 meter value."""
    if rms <= 20:
        return 0.0
    scale = max((threshold or 300.0) * 4.0, 2500.0)
    return round(min(1.0, math.sqrt((rms - 20.0) / scale)), 3)


class StreamTap:
    """Wraps source.stream so we can measure volume from the same audio stream."""

    def __init__(self, inner, recognizer, on_chunk):
        self._inner = inner
        self._recognizer = recognizer
        self._on_chunk = on_chunk

    def read(self, size):
        data = self._inner.read(size)
        if data:
            self._on_chunk(data, getattr(self._recognizer, "energy_threshold", None))
        return data

    def close(self):
        self._inner.close()


def is_local_origin(websocket):
    """Reject WebSocket connections coming from external websites."""
    origin = websocket.headers.get("origin")
    if origin is not None:
        parsed = urlparse(origin)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in LOCAL_HOSTS:
            return False
    client = websocket.client
    if client is not None and client.host not in LOCAL_HOSTS and client.host != "testclient":
        return False
    return True


class MrWhiteBridge:
    """Connects one browser client to Mr. White's shared session and mic thread."""

    def __init__(self, speech_mod=speech, engine_mod=engine, personality_mod=personality, timeout=LISTEN_TIMEOUT_UI):
        self.speech = speech_mod
        self.engine = engine_mod
        self.personality = personality_mod
        self.timeout = timeout

        # Lock shared session access because typed and spoken inputs can arrive together.
        self.session_lock = threading.Lock()
        self.stop_event = threading.Event()
        self.voice_thread = None
        self.loop = None
        self.queues = {}  # websocket -> asyncio.Queue for ordered, single-writer sends

        self.last_level_at = 0.0
        self.waiting_for_speech = False
        self.hearing_sent = False

    def send_event(self, event):
        """Queue one JSON event for connected browsers from any thread."""
        if self.loop is None or self.loop.is_closed():
            return

        def _push():
            for q in list(self.queues.values()):
                if event.get("type") == "level" and q.qsize() >= 32:
                    continue
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    pass

        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None

        if running is self.loop:
            _push()
        else:
            try:
                self.loop.call_soon_threadsafe(_push)
            except RuntimeError:
                pass

    def session_event(self):
        """Return a safe copy of the session fields needed by the UI."""
        with self.session_lock:
            s = self.engine.session
            return {
                "type": "session",
                "name": s["name"],
                "mode": s["mode"],
                "turns": s["turns"],
                "jokes_told": s["jokes_told"],
                "facts_told": s["facts_told"],
            }

    def is_listening(self):
        return (
            self.voice_thread is not None
            and self.voice_thread.is_alive()
            and not self.stop_event.is_set()
        )

    def on_audio_chunk(self, raw_bytes, threshold):
        """Compute in-memory mic level without saving or logging raw audio."""
        _peak, rms = self.speech.audio_levels(raw_bytes)
        now = time.monotonic()
        if now - self.last_level_at >= LEVEL_INTERVAL:
            self.last_level_at = now
            self.send_event({"type": "level", "value": normalize_level(rms, threshold)})

        # Light up "hearing" once speech rises above the ambient threshold.
        if self.waiting_for_speech and not self.hearing_sent and threshold and rms > threshold:
            self.hearing_sent = True
            self.send_event({"type": "status", "state": "hearing"})

    def process_turn(self, text):
        """Run one utterance through the rule engine while holding the session lock."""
        self.send_event({"type": "status", "state": "processing"})
        self.send_event({"type": "heard", "text": text})

        with self.session_lock:
            rule, reply = self.engine.respond(text)
            mode = self.engine.session["mode"]
            running = bool(self.engine.session["running"])

        self.send_event({"type": "reply", "text": reply, "rule": rule, "mode": mode})
        self.send_event(self.session_event())
        return running

    def start(self):
        """Mark session running and launch the background microphone thread."""
        if self.voice_thread is not None and self.voice_thread.is_alive():
            if not self.stop_event.is_set():
                return
            self.voice_thread.join(timeout=3.0)

        with self.session_lock:
            self.engine.session["running"] = True

        self.stop_event.clear()
        self.voice_thread = threading.Thread(target=self._listen_loop, daemon=True)
        self.voice_thread.start()

    def stop(self):
        """Signal the listening loop to stop and wait until the microphone closes."""
        self.stop_event.set()
        if self.voice_thread is not None and self.voice_thread.is_alive():
            self.voice_thread.join(timeout=3.0)

    def handle_text(self, text):
        """Handle typed input even when the microphone is off or unavailable."""
        still_running = self.process_turn(text)
        if not still_running and self.is_listening():
            self.stop()
            return
        if not still_running:
            # Keep typed chat working after a typed farewell.
            with self.session_lock:
                self.engine.session["running"] = True
        self.send_event({"type": "status", "state": "listening" if self.is_listening() else "idle"})

    def set_mode(self, mode):
        if mode not in self.personality.MODES:
            self.send_event({"type": "error", "message": f"Unknown mode: {mode}"})
            return
        with self.session_lock:
            self.personality.set_mode(mode)
        self.send_event(self.session_event())

    def reset_memory(self):
        with self.session_lock:
            self.engine.reset_session()
        self.send_event(self.session_event())

    def _listen_loop(self):
        """Background voice cycle: load model -> open mic -> stream continuously into Vosk."""
        try:
            if getattr(self.speech, "SPEECH_BACKEND", "vosk") == "vosk":
                self.speech.load_vosk_model()
            mic = self.speech.open_microphone()
        except Exception as exc:
            self.send_event({"type": "error", "message": str(exc)})
            self.send_event({"type": "status", "state": "idle"})
            return

        errors = 0
        try:
            # Entering `with mic as source` guarantees the microphone closes when the loop exits.
            with mic as source:
                if getattr(source, "stream", None) is None:
                    raise RuntimeError("Could not open the microphone stream.")

                # Prefer continuous Vosk streaming (zero 1s startup blackout, no clipped words).
                if getattr(self.speech, "SPEECH_BACKEND", "vosk") == "vosk" and hasattr(self.speech, "stream_listen"):
                    def _emit_chunk_level(chunk):
                        _peak, rms = self.speech.audio_levels(chunk)
                        now = time.monotonic()
                        if now - self.last_level_at >= LEVEL_INTERVAL:
                            self.last_level_at = now
                            self.send_event({"type": "level", "value": normalize_level(rms, 250.0)})

                    def _on_hearing(partial=""):
                        self.send_event({"type": "status", "state": "hearing"})
                        if partial:
                            self.send_event({"type": "partial", "text": partial})

                    self.send_event({"type": "status", "state": "listening"})
                    for status, payload in self.speech.stream_listen(
                        source,
                        self.stop_event,
                        on_chunk=_emit_chunk_level,
                        on_hearing=_on_hearing,
                        on_listening=lambda: self.send_event({"type": "status", "state": "listening"}),
                    ):
                        if self.stop_event.is_set():
                            break
                        if status == "ok":
                            norm = self.engine.normalize_text(payload)
                            if norm and norm not in self.engine.IGNORED_UTTERANCES:
                                errors = 0
                                spoken = payload[:1].upper() + payload[1:]
                                if not self.process_turn(spoken):
                                    self.stop_event.set()
                                    break
                            if not self.stop_event.is_set():
                                self.send_event({"type": "status", "state": "listening"})
                        else:
                            errors += 1
                            msg = self.speech.STATUS_TEXT.get(status, "Listening error.")
                            self.send_event({"type": "error", "message": f"{msg} ({payload})" if payload else msg})
                            if errors >= MAX_MIC_ERRORS:
                                break
                    return

                # Fallback for non-streaming backends or test doubles using listen().
                source.stream = StreamTap(source.stream, self.speech.recognizer, self.on_audio_chunk)
                self.speech.calibrate(source)

                while not self.stop_event.is_set():
                    with self.session_lock:
                        if not self.engine.session["running"]:
                            break

                    self.hearing_sent = False
                    self.waiting_for_speech = True
                    self.send_event({"type": "status", "state": "listening"})

                    try:
                        status, payload = self.speech.listen(source, timeout=self.timeout)
                    finally:
                        self.waiting_for_speech = False
                        self.hearing_sent = False

                    if self.stop_event.is_set():
                        break
                    if status == "silence":
                        continue

                    if status == "ok":
                        norm = self.engine.normalize_text(payload)
                        if norm and norm not in self.engine.IGNORED_UTTERANCES:
                            errors = 0
                            spoken = payload[:1].upper() + payload[1:]
                            if not self.process_turn(spoken):
                                break
                    elif status == "unclear":
                        errors = 0
                    else:
                        errors += 1
                        msg = self.speech.STATUS_TEXT.get(status, "Listening error.")
                        self.send_event({"type": "error", "message": f"{msg} ({payload})" if payload else msg})
                        if errors >= MAX_MIC_ERRORS:
                            break
        except Exception as exc:
            self.send_event({"type": "error", "message": f"Microphone error: {exc}"})
        finally:
            self.send_event({"type": "level", "value": 0.0})
            self.send_event({"type": "status", "state": "idle"})


def create_app(bridge=None):
    """Create the FastAPI app serving one HTML page and one WebSocket endpoint."""
    ctrl = bridge or MrWhiteBridge()

    @asynccontextmanager
    async def lifespan(_app):
        ctrl.loop = asyncio.get_running_loop()
        try:
            yield
        finally:
            ctrl.stop()
            ctrl.loop = None

    fastapi_app = FastAPI(title="Mr. White", lifespan=lifespan)
    fastapi_app.state.bridge = ctrl

    @fastapi_app.get("/")
    async def index():
        return FileResponse(INDEX_FILE)

    @fastapi_app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        if not is_local_origin(websocket):
            await websocket.close(code=1008)
            return

        await websocket.accept()
        if ctrl.loop is None:
            ctrl.loop = asyncio.get_running_loop()
        queue = asyncio.Queue(maxsize=256)
        queue.put_nowait({"type": "status", "state": "listening" if ctrl.is_listening() else "idle"})
        queue.put_nowait(ctrl.session_event())
        ctrl.queues[websocket] = queue

        async def _sender():
            while True:
                event = await queue.get()
                await websocket.send_json(event)

        sender_task = asyncio.create_task(_sender())
        try:
            while True:
                msg = await websocket.receive_json()
                kind = msg.get("type") if isinstance(msg, dict) else None

                if kind == "start":
                    await asyncio.to_thread(ctrl.start)
                elif kind == "stop":
                    await asyncio.to_thread(ctrl.stop)
                elif kind == "text":
                    text = msg.get("text", "")
                    if isinstance(text, str):
                        await asyncio.to_thread(ctrl.handle_text, text)
                elif kind == "reset_memory":
                    await asyncio.to_thread(ctrl.reset_memory)
                elif kind == "set_mode":
                    await asyncio.to_thread(ctrl.set_mode, msg.get("mode", ""))
                else:
                    queue.put_nowait({"type": "error", "message": "Unknown command."})
        except WebSocketDisconnect:
            pass
        finally:
            ctrl.queues.pop(websocket, None)
            sender_task.cancel()
            try:
                await sender_task
            except asyncio.CancelledError:
                pass

    return fastapi_app


app = create_app()
