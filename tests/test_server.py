"""FastAPI HTTP and WebSocket tests using a FakeSpeech double (no mic or Vosk model needed)."""

from array import array
import math
from pathlib import Path
import time
from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.server import MrWhiteBridge, create_app
from mr_white.engine import reset_session, session


class _FakeStream:
    """In-memory audio stream yielding synthetic 16-bit PCM sine-wave chunks."""

    def __init__(self, amplitude=1200):
        self.amplitude = amplitude
        self.closed = False

    def read(self, size):
        samples = array("h", (int(self.amplitude * math.sin(i * 0.2)) for i in range(max(1, size // 2))))
        return samples.tobytes()

    def close(self):
        self.closed = True


class _FakeMicContext:
    def __init__(self, stream):
        self._stream = stream

    def __enter__(self):
        return SimpleNamespace(stream=self._stream, SAMPLE_RATE=16000, CHUNK=512)

    def __exit__(self, exc_type, exc, tb):
        self._stream.close()
        return False


class FakeSpeech:
    """Deterministic speech stub for testing the WebSocket voice loop offline."""

    SPEECH_BACKEND = "vosk"
    STATUS_TEXT = {
        "silence": "I heard nothing.",
        "unclear": "Unclear speech.",
        "mic_error": "Mic error.",
        "network_error": "Network error.",
        "error": "Unexpected error.",
    }

    def __init__(self, utterances=None, fail_mic=False):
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


def _drain_until(ws, predicate, max_events=60):
    events = []
    for _ in range(max_events):
        msg = ws.receive_json()
        events.append(msg)
        if predicate(events):
            return events
    raise AssertionError(f"Predicate not satisfied within {max_events} events: {events}")


def test_index_serves_single_html_page_without_innerhtml_or_cdn():
    client = TestClient(create_app(MrWhiteBridge(speech_mod=FakeSpeech())))
    res = client.get("/")
    assert res.status_code == 200
    assert "MR. WHITE" in res.text

    html = Path("app/static/index.html").read_text(encoding="utf-8")
    assert "innerHTML" not in html
    assert "http://" not in html and "https://" not in html


@pytest.mark.parametrize("bad_origin", ["https://evil.example", "http://192.168.1.10:8000", "null"])
def test_websocket_rejects_non_local_origins(bad_origin):
    client = TestClient(create_app(MrWhiteBridge(speech_mod=FakeSpeech())))
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/ws", headers={"Origin": bad_origin}):
            pass
    assert exc_info.value.code == 1008


def test_websocket_text_mode_set_mode_and_reset():
    client = TestClient(create_app(MrWhiteBridge(speech_mod=FakeSpeech())))
    with client.websocket_connect("/ws", headers={"Origin": "http://127.0.0.1:8000"}) as ws:
        assert ws.receive_json() == {"type": "status", "state": "idle"}
        assert ws.receive_json()["type"] == "session"

        ws.send_json({"type": "text", "text": "my name is Ada"})
        ev = _drain_until(ws, lambda items: any(x["type"] == "status" and x["state"] == "idle" for x in items))
        assert any(x["type"] == "heard" and x["text"] == "my name is Ada" for x in ev)
        assert any(x["type"] == "reply" and x["rule"] == "name_store" and "Ada" in x["text"] for x in ev)

        ws.send_json({"type": "set_mode", "mode": "sarcastic"})
        mode_msg = ws.receive_json()
        assert mode_msg["type"] == "session" and mode_msg["mode"] == "sarcastic"

        ws.send_json({"type": "reset_memory"})
        reset_msg = ws.receive_json()
        assert reset_msg["type"] == "session"
        assert reset_msg["name"] is None
        assert reset_msg["mode"] == "normal"
        assert reset_msg["turns"] == 0


def test_websocket_start_sets_running_and_stop_releases_mic():
    session["running"] = False
    fake = FakeSpeech(utterances=[("ok", "tell me a joke")])
    bridge = MrWhiteBridge(speech_mod=fake, timeout=0.08)
    client = TestClient(create_app(bridge))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()

        ws.send_json({"type": "start"})
        events = _drain_until(ws, lambda items: any(x["type"] == "session" and x["jokes_told"] == 1 for x in items))
        assert session["running"] is True
        assert any(x["type"] == "level" and 0.0 < x["value"] <= 1.0 for x in events)
        assert any(x["type"] == "status" and x["state"] == "hearing" for x in events)
        assert any(x["type"] == "heard" and x["text"] == "Tell me a joke" for x in events)
        assert any(x["type"] == "reply" and x["rule"] == "joke" for x in events)

        ws.send_json({"type": "stop"})
        _drain_until(ws, lambda items: any(x["type"] == "status" and x["state"] == "idle" for x in items))
        assert fake.stream.closed is True


def test_websocket_mic_error_keeps_typed_mode_usable():
    fake = FakeSpeech(fail_mic=True)
    bridge = MrWhiteBridge(speech_mod=fake, timeout=0.08)
    client = TestClient(create_app(bridge))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()

        ws.send_json({"type": "start"})
        events = _drain_until(
            ws,
            lambda items: any(x["type"] == "error" for x in items)
            and any(x["type"] == "status" and x["state"] == "idle" for x in items),
        )
        assert any("Simulated missing microphone" in x["message"] for x in events if x["type"] == "error")

        ws.send_json({"type": "text", "text": "hello"})
        reply_events = _drain_until(ws, lambda items: any(x["type"] == "reply" and x["rule"] == "greeting" for x in items))
        assert any(x["type"] == "reply" and x["rule"] == "greeting" for x in reply_events)
