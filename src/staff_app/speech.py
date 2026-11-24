"""Speech to text for the staff voice reply: faster-whisper on the laptop, no internet needed after the first run.

The first start downloads the model (WHISPER_MODEL, "small" by default, ~0.5 GB) into the Hugging Face cache.
The browser sends audio as recorded (webm/ogg/mp4); faster-whisper decodes it itself.
"""
import io
import os
import threading

from faster_whisper import WhisperModel

MODEL_NAME = os.getenv("WHISPER_MODEL", "small")  # tiny / base / small / medium: bigger = more accurate, slower
LANGUAGE = "ru"  # staff answer in Russian

_model: WhisperModel | None = None
_lock = threading.Lock()


def load() -> WhisperModel:
    """Loads the model once (thread-safe). Slow the first time, instant afterwards."""
    global _model
    with _lock:
        if _model is None:
            _model = WhisperModel(MODEL_NAME, device="cpu", compute_type="int8")
        return _model


def transcribe(audio: bytes) -> str:
    """Audio file bytes -> recognized Russian text (empty string if nothing was said)."""
    segments, _ = load().transcribe(io.BytesIO(audio), language=LANGUAGE, beam_size=5, vad_filter=True)
    return " ".join(s.text.strip() for s in segments).strip()
