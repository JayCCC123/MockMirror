"""Prosodic / delivery features: speech rate, pauses, filler words.

Uses librosa purely on the audio signal for pause detection (silence gaps),
and simple text heuristics on the Whisper transcript for word count and
filler-word frequency. No ML model needed here — keeps the MVP fast and cheap.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

import librosa
import numpy as np

from app.services.audio import SAMPLE_RATE

# Common filler words/phrases across English and Mandarin mock-interview speech.
# Not yet calibrated against real recordings (see project issue #8) — this is a
# reasonable starting list, expect to tune it once real user audio comes in.
FILLER_WORDS = [
    "um", "uh", "umm", "uhh", "like", "you know", "i mean", "sort of", "kind of",
    "basically", "actually", "so yeah", "right",
    "嗯", "啊", "那个", "就是", "然后呢", "然后", "其实", "呃", "这个", "怎么说",
    "对吧", "你懂的", "反正",
]

_CJK_RE = re.compile(r"[一-鿿]")
_WORD_RE = re.compile(r"[A-Za-z']+")

# Silence gap between two speech segments longer than this counts as a pause.
# 0.2-0.4s is the commonly-cited range for a "perceptible" pause in speech
# fluency research; 0.3s picked as the midpoint pending real-data calibration.
PAUSE_THRESHOLD_SEC = 0.3
SILENCE_TOP_DB = 30


@dataclass
class ProsodyResult:
    duration_sec: float
    words_per_minute: float
    filler_word_count: int
    filler_words: dict = field(default_factory=dict)
    pause_count: int = 0
    pause_total_sec: float = 0.0


def _count_words(transcript: str) -> int:
    cjk_count = len(_CJK_RE.findall(transcript))
    latin_words = len(_WORD_RE.findall(_CJK_RE.sub(" ", transcript)))
    return cjk_count + latin_words


def _count_fillers(transcript: str) -> dict[str, int]:
    text = transcript.lower()
    counts: dict[str, int] = {}
    for word in FILLER_WORDS:
        if _CJK_RE.search(word):
            n = text.count(word)
        else:
            n = len(re.findall(rf"\b{re.escape(word)}\b", text))
        if n:
            counts[word] = n
    return counts


def _detect_pauses(y: np.ndarray, sr: int, total_duration: float) -> tuple[int, float]:
    if y.size == 0:
        return 0, 0.0

    intervals = librosa.effects.split(y, top_db=SILENCE_TOP_DB)
    if intervals.size == 0:
        return 0, 0.0

    boundaries = [0.0] + [t / sr for pair in intervals for t in pair] + [total_duration]
    # boundaries alternate: gap, speech, gap, speech, ..., gap
    gaps = []
    for i in range(0, len(boundaries) - 1, 2):
        gap = boundaries[i + 1] - boundaries[i]
        if gap > PAUSE_THRESHOLD_SEC:
            gaps.append(gap)

    return len(gaps), float(sum(gaps))


def analyze(audio: Path | np.ndarray, transcript: str, duration_hint_sec: float = 0.0) -> ProsodyResult:
    if isinstance(audio, Path):
        y, sr = librosa.load(str(audio), sr=None, mono=True)
    else:
        y, sr = audio, SAMPLE_RATE
    duration = float(librosa.get_duration(y=y, sr=sr)) if y.size else duration_hint_sec

    word_count = _count_words(transcript)
    wpm = (word_count / duration * 60) if duration > 0 else 0.0

    filler_words = _count_fillers(transcript)
    filler_total = sum(filler_words.values())

    pause_count, pause_total = _detect_pauses(y, sr, duration)

    return ProsodyResult(
        duration_sec=duration,
        words_per_minute=round(wpm, 1),
        filler_word_count=filler_total,
        filler_words=filler_words,
        pause_count=pause_count,
        pause_total_sec=round(pause_total, 2),
    )
