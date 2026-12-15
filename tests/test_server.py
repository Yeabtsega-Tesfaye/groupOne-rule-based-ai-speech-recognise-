"""FastAPI HTTP and WebSocket tests using an injected FakeSpeech backend."""

from array import array
import math
import time
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.server import AgentController, create_app
from mr_white.engine import reset_session


class _FakeStream:
    """In-memory audio chunk source producing synthetic 16-bit PCM sine waves."""

    def __init__(self, amplitude: int = 1200) -> None:
        self.amplitude = amplitude
        self.closed = False

    def read(self, size: int) -> bytes:
        samples = array(
            "h",
            (int(self.amplitude * math.sin(i * 0.2)) for i in range(max(1, size // 2))),
        )
        return samples.tobytes()

    def close(self) -> None:
        self.closed = True


class _FakeMicContext:
    def __init__(self, stream: _FakeStream) -> None:
        self._stream = stream

    def __enter__(self):
        return SimpleNamespace(stream=self._stream, SAMPLE_RATE=16000, CHUNK=512)

    def __exit__(self, exc_type, exc, tb):
        self._stream.close()
        return False


class FakeSpeech:
    """Deterministic speech module double requiring no microphone or Vosk files."""

    SPEECH_BACKEND = "vosk"
    STATUS_TEXT = {
        "silence": "I heard nothing.",
        "unclear": "Unclear speech.",
        "mic_error": "Mic error.",
        "network_error": "Network error.",
        "error": "Unexpected error.",
    }

    def __init__(self, utterances=None, fail_mic: bool = False) -> None:
        self.utterances = list(utterances or [])
        self.fail_mic = fail_mic
        self.vosk_model = None
        self.recognizer = SimpleNamespace(energy_threshold=300.0)
        self.stream = _FakeStream()

    def load_vosk_model(self):
        self.vosk_model = object()
        return self.vosk_model

    def open_microphone(self):
        if self.fail_mic:
            raise RuntimeError("Simulated missing microphone")
        self.stream = _FakeStream()
        return _FakeMicContext(self.stream)

    def calibrate(self, source):
        source.stream.read(512)
        return 300.0

    @staticmethod
    def audio_levels(raw_bytes):
        samples = array("h")
        samples.frombytes(raw_bytes[: len(raw_bytes) // 2 * 2])
        if not samples:
            return 0, 0.0
        peak = max(abs(v) for v in samples)
        rms = math.sqrt(sum(v * v for v in samples) / len(samples))
        return peak, rms

    def listen(self, source, timeout=1.5, phrase_time_limit=10):
        # Exercise the stream tap so level and hearing events are produced
        source.stream.read(1024)
        if self.utterances:
            return self.utterances.pop(0)
        time.sleep(min(0.08, timeout))
        return ("silence", None)


@pytest.fixture(autouse=True)
def clean_session():
    reset_session()
    yield
    reset_session()


def _drain_until(ws, predicate, max_events: int = 80):
    events = []
    for _ in range(max_events):
        msg = ws.receive_json()
        events.append(msg)
        if predicate(events):
            return events
    raise AssertionError(f"Did not satisfy predicate within {max_events} events. Got: {events}")


def test_http_endpoints_and_csp_headers():
    client = TestClient(create_app(AgentController(speech_backend=FakeSpeech())))

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    root = client.get("/")
    assert root.status_code == 200
    assert "MR. WHITE" in root.text
    csp = root.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp

    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200


@pytest.mark.parametrize("bad_origin", ["https://evil.example", "http://192.168.1.10:8000", "null"])
def test_websocket_rejects_non_local_origins(bad_origin):
    client = TestClient(create_app(AgentController(speech_backend=FakeSpeech())))
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws", headers={"Origin": bad_origin}):
            pass
    assert exc_info.value.code == 1008


def test_websocket_accepts_local_origin():
    client = TestClient(create_app(AgentController(speech_backend=FakeSpeech())))
    with client.websocket_connect("/ws", headers={"Origin": "http://127.0.0.1:8000"}) as ws:
        initial = [ws.receive_json(), ws.receive_json(), ws.receive_json()]
        assert [m["type"] for m in initial] == ["system", "status", "session"]
        assert initial[1]["state"] == "idle"


def test_websocket_text_mode_set_mode_and_reset():
    client = TestClient(create_app(AgentController(speech_backend=FakeSpeech())))
    with client.websocket_connect("/ws") as ws:
        for _ in range(3):
            ws.receive_json()

        ws.send_json({"type": "text", "text": "my name is Ada"})
        ev = _drain_until(ws, lambda items: any(x["type"] == "status" and x["state"] == "idle" for x in items))
        assert any(x["type"] == "heard" and x["text"] == "my name is Ada" for x in ev)
        assert any(x["type"] == "reply" and x["rule"] == "name_store" and "Ada" in x["text"] for x in ev)
        sessions = [x for x in ev if x["type"] == "session"]
        assert sessions[-1]["name"] == "Ada"
        assert sessions[-1]["turns"] == 1

        ws.send_json({"type": "set_mode", "mode": "sarcastic"})
        mode_events = _drain_until(ws, lambda items: any(x["type"] == "session" for x in items))
        assert mode_events[-1]["mode"] == "sarcastic"

        ws.send_json({"type": "set_mode", "mode": "invalid_mode"})
        err_events = _drain_until(ws, lambda items: any(x["type"] == "error" for x in items))
        assert err_events[-1]["type"] == "error"

        ws.send_json({"type": "text", "text": "what is five plus three"})
        math_ev = _drain_until(ws, lambda items: any(x["type"] == "status" and x["state"] == "idle" for x in items))
        assert any(x["type"] == "reply" and x["rule"] == "math" and "8" in x["text"] for x in math_ev)

        ws.send_json({"type": "reset_memory"})
        reset_ev = _drain_until(ws, lambda items: any(x["type"] == "session" for x in items))
        last_sess = [x for x in reset_ev if x["type"] == "session"][-1]
        assert last_sess["name"] is None
        assert last_sess["mode"] == "normal"
        assert last_sess["turns"] == 0
        assert last_sess["history"] == []


def test_websocket_voice_loop_levels_and_stop():
    fake = FakeSpeech(utterances=[("ok", "tell me a joke")])
    ctrl = AgentController(speech_backend=fake, listen_timeout=0.08)
    client = TestClient(create_app(ctrl))

    with client.websocket_connect("/ws") as ws:
        for _ in range(3):
            ws.receive_json()

        ws.send_json({"type": "start"})
        events = _drain_until(
            ws,
            lambda items: any(x["type"] == "session" and x["jokes_told"] == 1 for x in items),
        )

        assert any(x["type"] == "system" and x["model_loaded"] and x["mic_connected"] for x in events)
        assert any(x["type"] == "level" and 0.0 < x["value"] <= 1.0 for x in events)
        assert any(x["type"] == "status" and x["state"] == "hearing" for x in events)
        assert any(x["type"] == "heard" and x["text"] == "Tell me a joke" for x in events)
        assert any(x["type"] == "reply" and x["rule"] == "joke" for x in events)

        ws.send_json({"type": "stop"})
        stop_events = _drain_until(
            ws,
            lambda items: any(x["type"] == "status" and x["state"] == "idle" for x in items),
        )
        assert any(x["type"] == "system" and not x["mic_connected"] for x in stop_events)


def test_websocket_voice_farewell_stops_loop():
    fake = FakeSpeech(utterances=[("ok", "goodbye")])
    ctrl = AgentController(speech_backend=fake, listen_timeout=0.08)
    client = TestClient(create_app(ctrl))

    with client.websocket_connect("/ws") as ws:
        for _ in range(3):
            ws.receive_json()

        ws.send_json({"type": "start"})
        events = _drain_until(
            ws,
            lambda items: any(x["type"] == "reply" and x["rule"] == "farewell" for x in items)
            and any(x["type"] == "status" and x["state"] == "idle" for x in items),
        )
        assert any(x["type"] == "reply" and x["rule"] == "farewell" for x in events)


def test_websocket_mic_error_keeps_typed_mode_alive():
    fake = FakeSpeech(fail_mic=True)
    ctrl = AgentController(speech_backend=fake, listen_timeout=0.08)
    client = TestClient(create_app(ctrl))

    with client.websocket_connect("/ws") as ws:
        for _ in range(3):
            ws.receive_json()

        ws.send_json({"type": "start"})
        err_events = _drain_until(
            ws,
            lambda items: any(x["type"] == "error" for x in items)
            and any(x["type"] == "status" and x["state"] == "idle" for x in items),
        )
        assert any("Simulated missing microphone" in x["message"] for x in err_events if x["type"] == "error")

        ws.send_json({"type": "text", "text": "hello"})
        reply_events = _drain_until(
            ws,
            lambda items: any(x["type"] == "reply" and x["rule"] == "greeting" for x in items),
        )
        assert any(x["type"] == "reply" and x["rule"] == "greeting" for x in reply_events)
