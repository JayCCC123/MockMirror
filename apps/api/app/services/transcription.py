"""Speech-to-text via OpenAI's Whisper API.

MVP note: each answer is recorded as its own single-speaker clip (candidate
answers one displayed question per recording), so we don't need speaker
diarization (pyannote) on this path — that's only needed if someone uploads a
raw two-person interview recording, which is a future extension, not the MVP
happy path.
"""

from dataclasses import dataclass
from pathlib import Path

from openai import OpenAI

from app.config import get_settings

settings = get_settings()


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


def transcribe(audio_path: Path) -> TranscriptionResult:
    if not settings.openai_api_key:
        # No key configured yet — return an empty stub so the pipeline still
        # runs end-to-end during local setup before secrets are provided.
        return TranscriptionResult(text="", duration_sec=0.0, segments=[])

    client = OpenAI(api_key=settings.openai_api_key)
    with open(audio_path, "rb") as f:
        resp = client.audio.transcriptions.create(
            model="whisper-1",
            file=f,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

    segments = [
        TranscriptSegment(start=s["start"], end=s["end"], text=s["text"])
        for s in (resp.segments or [])
    ]
    duration = segments[-1].end if segments else float(getattr(resp, "duration", 0.0) or 0.0)
    return TranscriptionResult(text=resp.text, duration_sec=duration, segments=segments)
