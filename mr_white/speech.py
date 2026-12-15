"""Offline Vosk speech input and microphone helpers (based on Section 8 of Mr_White.ipynb)."""

from array import array
import audioop
import contextlib
import ctypes
import json
import math
import os
from pathlib import Path
import sys

os.environ.setdefault("JACK_NO_START_SERVER", "1")      # stop JACK from trying to launch itself

import speech_recognition as sr
from vosk import KaldiRecognizer, Model, SetLogLevel

SetLogLevel(-1)                                          # silence Vosk's own logging

PROJECT_DIR = Path(__file__).resolve().parent.parent


def default_model_dir():
    """Pick the strongest available offline English Vosk model in models/."""
    for name in ("vosk-model-en-us-0.22", "vosk-model-en-us-0.22-lgraph", "vosk-model-small-en-us-0.15"):
        candidate = PROJECT_DIR / "models" / name
        if (candidate / "am").exists():
            return candidate
    return PROJECT_DIR / "models" / "vosk-model-small-en-us-0.15"


MODEL_DIR = default_model_dir()
SPEECH_BACKEND = "vosk"

_alsa_handler = None


def _silence_alsa_warnings():
    """Install an empty ALSA error handler so 'ALSA lib ...' lines are not printed."""
    global _alsa_handler
    try:
        handler_type = ctypes.CFUNCTYPE(
            None,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
        )
        _alsa_handler = handler_type(lambda *args: None)  # keep a reference so it isn't garbage-collected
        ctypes.cdll.LoadLibrary("libasound.so.2").snd_lib_error_set_handler(_alsa_handler)
    except OSError:
        pass                                              # not on Linux/ALSA: nothing to silence


_silence_alsa_warnings()


@contextlib.contextmanager
def quiet_c_stderr():
    """Temporarily send C-library stderr (JACK/ALSA chatter) to /dev/null. Python errors are unaffected."""
    sys.stderr.flush()
    saved_fd = os.dup(2)
    devnull_fd = os.open(os.devnull, os.O_WRONLY)
    try:
        os.dup2(devnull_fd, 2)
        yield
    finally:
        os.dup2(saved_fd, 2)
        os.close(saved_fd)
        os.close(devnull_fd)


class QuietMicrophone(sr.Microphone):
    """sr.Microphone whose start-up (PortAudio/JACK probing) does not spam the output."""

    def __init__(self, *args, **kwargs):
        with quiet_c_stderr():
            super().__init__(*args, **kwargs)

    def __enter__(self):
        with quiet_c_stderr():
            return super().__enter__()


# ----- Settings -----
SAMPLE_RATE = 16000        # native rate Vosk expects
STREAM_CHUNK = 800         # 50 ms of 16 kHz mono audio per read
STREAM_FRAME_BYTES = 1600  # feed Vosk in >= 50 ms (1600-byte) 16 kHz frames
LISTEN_TIMEOUT = 6         # seconds to wait for speech to START (used by listen())
PHRASE_LIMIT = 10          # maximum seconds for ONE spoken phrase
_env_mic = os.environ.get("MR_WHITE_MIC_INDEX")
MIC_INDEX = int(_env_mic) if _env_mic is not None and _env_mic.strip() else None

recognizer = sr.Recognizer()
recognizer.dynamic_energy_threshold = False   # prevent loud words from pushing threshold too high
recognizer.phrase_threshold = 0.15            # catch short commands like "hi" or "exit"
recognizer.pause_threshold = 0.8              # seconds of silence that end a phrase
recognizer.non_speaking_duration = 0.6        # keep slightly more pre-roll before speech starts

vosk_model = None                             # loaded once by load_vosk_model()

STATUS_TEXT = {
    "silence":       "I heard nothing. Speak when you're ready.",
    "unclear":       "I heard something, but I couldn't decode any words. Try again, a bit closer to the microphone.",
    "mic_error":     "The microphone stream failed. Check that it is connected and not muted.",
    "network_error": "The online recognizer is unreachable. Check your internet, or set SPEECH_BACKEND = 'vosk'.",
    "error":         "Something unexpected went wrong while listening.",
}


def load_vosk_model(path=None):
    """Load the Vosk model once (takes a second or two). Raises a clear error if the folder is wrong."""
    global vosk_model
    if vosk_model is not None:
        return vosk_model
    path = Path(default_model_dir() if path is None else path)
    if not (path / "am").exists():
        raise FileNotFoundError(
            f"No Vosk model files in: {path}\n"
            f"Check MODEL_DIR and that the zip was fully unzipped."
        )
    vosk_model = Model(str(path))
    return vosk_model


def list_microphones():
    """Return every audio device name PortAudio can see, ordered by index."""
    with quiet_c_stderr():
        return sr.Microphone.list_microphone_names()


def _supports_sample_rate(rate):
    """Check whether the selected input device accepts `rate` Hz natively (e.g. via PipeWire)."""
    try:
        import pyaudio

        with quiet_c_stderr():
            pa = pyaudio.PyAudio()
            try:
                device = MIC_INDEX
                if device is None:
                    device = pa.get_default_input_device_info()["index"]
                return bool(
                    pa.is_format_supported(
                        rate,
                        input_device=device,
                        input_channels=1,
                        input_format=pyaudio.paInt16,
                    )
                )
            finally:
                pa.terminate()
    except Exception:
        return False


def open_microphone():
    """Open the microphone at 16 kHz directly when supported so PipeWire resamples cleanly."""
    try:
        if _supports_sample_rate(SAMPLE_RATE):
            return QuietMicrophone(
                device_index=MIC_INDEX,
                sample_rate=SAMPLE_RATE,
                chunk_size=STREAM_CHUNK,
            )
        return QuietMicrophone(device_index=MIC_INDEX)
    except (OSError, AttributeError) as exc:        # no device / PyAudio missing
        raise RuntimeError(
            f"Could not open a microphone ({exc}). Check your input device in the system sound settings."
        ) from exc


def calibrate(source, seconds=1.0):
    """Measure background noise and clamp threshold so clicks cannot deafen the recognizer."""
    recognizer.adjust_for_ambient_noise(source, duration=seconds)
    recognizer.energy_threshold = max(80.0, min(recognizer.energy_threshold, 600.0))
    return recognizer.energy_threshold


def audio_levels(raw_bytes):
    """Return (peak, rms) of 16-bit mono PCM samples in memory."""
    samples = array("h")
    samples.frombytes(raw_bytes[: len(raw_bytes) // 2 * 2])
    if not samples:
        return 0, 0.0
    peak = max(abs(v) for v in samples)
    rms = math.sqrt(sum(v * v for v in samples) / len(samples))
    return peak, rms


def transcribe(audio):
    """Convert sr.AudioData to text with the chosen backend. Returns '' when nothing was recognised."""
    if SPEECH_BACKEND == "vosk":
        if vosk_model is None:
            raise RuntimeError("Vosk model not loaded. Call load_vosk_model() first.")
        vosk_rec = KaldiRecognizer(vosk_model, SAMPLE_RATE)         # fresh recognizer per phrase = no leftover state
        raw = audio.get_raw_data(convert_rate=SAMPLE_RATE, convert_width=2)
        vosk_rec.AcceptWaveform(raw)
        return json.loads(vosk_rec.FinalResult()).get("text", "").strip()
    if SPEECH_BACKEND == "google":
        return recognizer.recognize_google(audio)                   # needs internet
    raise ValueError(f"Unknown SPEECH_BACKEND: {SPEECH_BACKEND!r}")


class _AudioConditioner:
    """Remove DC offset and gently boost quiet microphones without pumping silence."""

    def __init__(self, width=2):
        self.width = width
        self.dc_mean = 0.0
        self.speech_peak = 0.0
        self.gain = 1.0

    def process(self, chunk):
        if not chunk:
            return chunk

        # Smoothly track and subtract any steady DC bias from laptop sound hardware.
        avg = audioop.avg(chunk, self.width)
        self.dc_mean = 0.85 * self.dc_mean + 0.15 * avg
        clean = audioop.bias(chunk, self.width, -int(round(self.dc_mean)))

        peak = audioop.max(clean, self.width)
        rms = audioop.rms(clean, self.width)

        # Only update gain target during active speech (above room noise), never during pauses.
        if rms > 120:
            self.speech_peak = float(peak) if self.speech_peak == 0 else (0.9 * self.speech_peak + 0.1 * peak)

        if 0 < self.speech_peak < 9000:
            target_gain = min(3.5, 9000.0 / self.speech_peak)
        else:
            target_gain = 1.0

        self.gain = 0.95 * self.gain + 0.05 * target_gain
        if peak > 0:
            safe_gain = min(self.gain, 24000.0 / peak)
        else:
            safe_gain = 1.0

        if safe_gain > 1.05:
            return audioop.mul(clean, self.width, safe_gain)
        return clean


def stream_listen(source, stop_event, on_chunk=None, on_hearing=None, on_listening=None):
    """Stream raw mic chunks directly into Vosk so opening syllables are never clipped."""
    if vosk_model is None:
        raise RuntimeError("Vosk model not loaded. Call load_vosk_model() first.")

    vosk_rec = KaldiRecognizer(vosk_model, SAMPLE_RATE)
    conditioner = _AudioConditioner(width=source.SAMPLE_WIDTH)
    ratecv_state = None
    pending = bytearray()
    last_partial = ""

    while not stop_event.is_set():
        try:
            chunk = source.stream.read(source.CHUNK)
        except OSError as exc:
            yield ("mic_error", str(exc))
            return

        if not chunk:
            break

        chunk = conditioner.process(chunk)
        if on_chunk is not None:
            on_chunk(chunk)

        if source.SAMPLE_RATE != SAMPLE_RATE:
            chunk, ratecv_state = audioop.ratecv(
                chunk, source.SAMPLE_WIDTH, 1, source.SAMPLE_RATE, SAMPLE_RATE, ratecv_state
            )

        pending.extend(chunk)
        if len(pending) < STREAM_FRAME_BYTES:
            continue

        frame = bytes(pending)
        pending.clear()

        if vosk_rec.AcceptWaveform(frame):
            text = json.loads(vosk_rec.Result()).get("text", "").strip()
            last_partial = ""
            if text:
                yield ("ok", text)
            elif on_listening is not None:
                on_listening()
        else:
            partial = json.loads(vosk_rec.PartialResult()).get("partial", "").strip()
            if partial and partial != last_partial:
                last_partial = partial
                if on_hearing is not None:
                    on_hearing(partial)


def listen(source, timeout=LISTEN_TIMEOUT, phrase_time_limit=PHRASE_LIMIT):
    """Listen for ONE phrase. Returns (status, payload). Ordinary problems never raise."""
    try:
        audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
    except sr.WaitTimeoutError:
        return ("silence", None)
    except OSError as exc:
        return ("mic_error", str(exc))
    try:
        text = transcribe(audio)
    except sr.UnknownValueError:
        return ("unclear", None)
    except sr.RequestError as exc:
        return ("network_error", str(exc))
    except Exception as exc:                                         # a bug here must not kill the session
        return ("error", f"{type(exc).__name__}: {exc}")
    return ("ok", text) if text else ("unclear", None)
