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
        # PyAudio's stream.read(frames) returns `frames` 16-bit samples (size * 2 bytes).
        samples = array("h", (int(self.amplitude * math.sin(i * 0.2)) for i in range(max(1, size))))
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


def test_stream_listen_resamples_and_emits_hearing_without_clipping(monkeypatch):
    import json
    import threading
    from mr_white import speech as real_speech

    calls = {"chunks": 0, "hearing": [], "listening": 0}

    class _FakeKaldi:
        def __init__(self, model, rate):
            self.rate = rate
            self.step = 0

        def AcceptWaveform(self, data):
            self.step += 1
            return self.step in (2, 3)

        def PartialResult(self):
            return json.dumps({"partial": "hello" if self.step == 1 else ""})

        def Result(self):
            return json.dumps({"text": "" if self.step == 2 else "hello mr white"})

    monkeypatch.setattr(real_speech, "vosk_model", object())
    monkeypatch.setattr(real_speech, "KaldiRecognizer", _FakeKaldi)

    stream = _FakeStream(amplitude=1400)
    # 2400 samples @ 48 kHz = 50 ms -> resamples to 1600 bytes @ 16 kHz per read
    source = SimpleNamespace(stream=stream, SAMPLE_RATE=48000, SAMPLE_WIDTH=2, CHUNK=2400)
    stop_event = threading.Event()

    results = []
    for item in real_speech.stream_listen(
        source,
        stop_event,
        on_chunk=lambda _c: calls.__setitem__("chunks", calls["chunks"] + 1),
        on_hearing=lambda partial="": calls["hearing"].append(partial),
        on_listening=lambda: calls.__setitem__("listening", calls["listening"] + 1),
    ):
        results.append(item)
        stop_event.set()

    assert results == [("ok", "hello mr white")]
    assert calls["chunks"] == 3
    assert calls["hearing"] == ["hello"]
    assert calls["listening"] == 1


def test_audio_conditioner_removes_dc_and_lifts_quiet_mic():
    import audioop
    from mr_white.speech import _AudioConditioner

    cond = _AudioConditioner(width=2)
    # Quiet 400-amplitude speech riding on a +600 DC offset
    raw = array("h", (int(600 + 400 * math.sin(i * 0.2)) for i in range(800))).tobytes()
    out = raw
    for _ in range(25):
        out = cond.process(raw)

    assert abs(audioop.avg(out, 2)) < 120
    assert audioop.max(out, 2) > 900
    assert audioop.max(out, 2) <= 24000


def test_websocket_streaming_bridge_loop_and_stop():
    class StreamingFakeSpeech(FakeSpeech):
        def stream_listen(self, source, stop_event, on_chunk=None, on_hearing=None, on_listening=None):
            chunk = source.stream.read(800)
            if on_chunk:
                on_chunk(chunk)
            if on_hearing:
                on_hearing("what is")
            yield ("ok", "what is five plus three")
            while not stop_event.is_set():
                time.sleep(0.02)

    fake = StreamingFakeSpeech()
    client = TestClient(create_app(MrWhiteBridge(speech_mod=fake)))

    with client.websocket_connect("/ws") as ws:
        ws.receive_json()
        ws.receive_json()
        ws.send_json({"type": "start"})
        events = _drain_until(ws, lambda items: any(x["type"] == "session" and x["turns"] == 1 for x in items))
        assert any(x["type"] == "level" and x["value"] > 0 for x in events)
        assert any(x["type"] == "status" and x["state"] == "hearing" for x in events)
        assert any(x["type"] == "partial" and x["text"] == "what is" for x in events)
        assert any(x["type"] == "reply" and x["rule"] == "math" and "8" in x["text"] for x in events)

        ws.send_json({"type": "stop"})
        _drain_until(ws, lambda items: any(x["type"] == "status" and x["state"] == "idle" for x in items))
        assert fake.stream.closed is True


