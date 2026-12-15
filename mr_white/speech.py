"""Offline Vosk speech input and microphone helpers (extracted from Section 8 of Mr_White.ipynb)."""

from array import array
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
MODEL_DIR = PROJECT_DIR / "models" / "vosk-model-small-en-us-0.15"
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
SAMPLE_RATE = 16000        # rate Vosk needs; recorded audio is converted to this
LISTEN_TIMEOUT = 6         # seconds to wait for speech to START
PHRASE_LIMIT = 10          # maximum seconds for ONE spoken phrase
MIC_INDEX = None           # None = system default; see list_microphones()

recognizer = sr.Recognizer()
recognizer.dynamic_energy_threshold = True    # adapt to room noise while running
recognizer.pause_threshold = 0.8              # seconds of silence that end a phrase
recognizer.non_speaking_duration = 0.5        # must not exceed pause_threshold

vosk_model = None                             # loaded once by load_vosk_model()

STATUS_TEXT = {
    "silence":       "I heard nothing. Speak when you're ready.",
    "unclear":       "I heard something, but I couldn't decode any words. Try again, a bit closer to the microphone.",
    "mic_error":     "The microphone stream failed. Check that it is connected and not muted.",
    "network_error": "The online recognizer is unreachable. Check your internet, or set SPEECH_BACKEND = 'vosk'.",
    "error":         "Something unexpected went wrong while listening.",
}


def load_vosk_model(path=MODEL_DIR):
    """Load the Vosk model once (takes a second or two). Raises a clear error if the folder is wrong."""
    global vosk_model
    if vosk_model is not None:
        return vosk_model
    path = Path(path)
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


def open_microphone():
    """Create the Microphone object, converting low-level failures into one readable error."""
    try:
        return QuietMicrophone(device_index=MIC_INDEX)      # device's own rate; transcribe() converts to 16 kHz
    except (OSError, AttributeError) as exc:        # no device / PyAudio missing
        raise RuntimeError(
            f"Could not open a microphone ({exc}). Check your input device in the system sound settings."
        ) from exc


def calibrate(source, seconds=1.0):
    """Measure background noise so the recognizer can tell speech from silence."""
    recognizer.adjust_for_ambient_noise(source, duration=seconds)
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
