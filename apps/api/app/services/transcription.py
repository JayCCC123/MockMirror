"""Speech-to-text via a LOCAL Whisper model (faster-whisper).

No API key or network call at inference time — the model weights download once
on first use (to the HuggingFace cache) and then run fully offline on CPU or GPU.
Model size / device are configured in app.config (WHISPER_MODEL_SIZE etc.).

MVP note: each answer is recorded as its own single-speaker clip (candidate
answers one displayed question per recording), so we don't need speaker
diarization (pyannote) on this path — that's only needed if someone uploads a
raw two-person interview recording, which is a future extension, not the MVP
happy path.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.config import get_settings

# Sizes/flags that mean "don't transcribe" — return an empty stub so the
# pipeline still runs end-to-end (used in tests and pre-setup smoke runs).
_DISABLED_SIZES = {"", "off", "none", "stub"}

# faster-whisper's WhisperModel is expensive to construct (loads weights into
# memory), so keep one instance per (size, device, compute_type) config.
_model_cache: dict[tuple[str, str, str], object] = {}


@dataclass
class TranscriptSegment:
    start: float
    end: float
    text: str


@dataclass
class TranscriptionResult:
    text: str
    duration_sec: float
    segments: list[TranscriptSegment]


def _get_model(size: str, device: str, compute_type: str):
    key = (size, device, compute_type)
    model = _model_cache.get(key)
    if model is None:
        # Imported lazily so the dependency (and its weight download) is only
        # touched when transcription is actually enabled.
        from faster_whisper import WhisperModel

        model = WhisperModel(size, device=device, compute_type=compute_type)
        _model_cache[key] = model
    return model


def transcribe(audio: Path | np.ndarray) -> TranscriptionResult:
    """Accept a calibration file or an already decoded 16 kHz mono recording."""
    settings = get_settings()
    size = (settings.whisper_model_size or "").strip()
    if size.lower() in _DISABLED_SIZES:
        return TranscriptionResult(text="", duration_sec=0.0, segments=[])

    model = _get_model(size, settings.whisper_device, settings.whisper_compute_type)
    language = settings.whisper_language.strip() or None
    segments_iter, info = model.transcribe(str(audio) if isinstance(audio, Path) else audio, language=language)

    segments = [
        TranscriptSegment(start=s.start, end=s.end, text=s.text) for s in segments_iter
    ]
    text = "".join(s.text for s in segments).strip()
    duration = float(getattr(info, "duration", 0.0) or 0.0)
    if not duration and segments:
        duration = segments[-1].end
    return TranscriptionResult(text=text, duration_sec=duration, segments=segments)
