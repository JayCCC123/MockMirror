import numpy as np
import pytest
import soundfile as sf

from app.services import prosody

SR = 16000


def _tone(duration_sec: float, freq: float = 440.0, sr: int = SR) -> np.ndarray:
    t = np.linspace(0, duration_sec, int(duration_sec * sr), endpoint=False)
    return 0.5 * np.sin(2 * np.pi * freq * t).astype(np.float32)


def _silence(duration_sec: float, sr: int = SR) -> np.ndarray:
    return np.zeros(int(duration_sec * sr), dtype=np.float32)


def _write_wav(tmp_path, name: str, y: np.ndarray, sr: int = SR):
    path = tmp_path / name
    sf.write(str(path), y, sr)
    return path


def test_detects_pauses_between_speech_bursts(tmp_path):
    # speech - 0.6s pause - speech - 0.7s pause - speech, with short leading/
    # trailing silence that's below the pause threshold and shouldn't count.
    y = np.concatenate(
        [
            _silence(0.05),
            _tone(1.0),
            _silence(0.6),
            _tone(1.0),
            _silence(0.7),
            _tone(0.5),
            _silence(0.05),
        ]
    )
    path = _write_wav(tmp_path, "bursts.wav", y)

    result = prosody.analyze(path, transcript="")

    assert result.pause_count == 2
    # librosa.effects.split works in ~32ms frames (default hop_length=512 @
    # 16kHz), so gap edges aren't detected to the sample — allow slack.
    assert result.pause_total_sec == pytest.approx(1.3, abs=0.3)
    assert result.duration_sec == pytest.approx(3.9, abs=0.05)


def test_short_gaps_below_threshold_are_not_pauses(tmp_path):
    # Two 0.1s gaps — well under PAUSE_THRESHOLD_SEC (0.3s) — should not be
    # counted as pauses (natural micro-gaps between words, not hesitation).
    y = np.concatenate([_tone(0.5), _silence(0.1), _tone(0.5), _silence(0.1), _tone(0.5)])
    path = _write_wav(tmp_path, "micro_gaps.wav", y)

    result = prosody.analyze(path, transcript="")

    assert result.pause_count == 0
    assert result.pause_total_sec == pytest.approx(0.0, abs=0.05)


def test_words_per_minute_from_transcript_and_duration(tmp_path):
    # 10 words over 30s of audio -> 20 words/minute, regardless of what's
    # actually in the audio (wpm is transcript-word-count / duration).
    path = _write_wav(tmp_path, "thirty_sec.wav", _silence(30.0))
    transcript = "one two three four five six seven eight nine ten"

    result = prosody.analyze(path, transcript=transcript)

    assert result.words_per_minute == pytest.approx(20.0, abs=0.5)


def test_words_per_minute_counts_cjk_characters_individually(tmp_path):
    path = _write_wav(tmp_path, "ten_sec.wav", _silence(10.0))
    # 10 Chinese characters over 10s -> 60 "words" (characters) per minute.
    transcript = "我今天准备了一个例子"

    result = prosody.analyze(path, transcript=transcript)

    assert result.words_per_minute == pytest.approx(60.0, abs=1.0)


@pytest.mark.parametrize(
    "transcript,expected",
    [
        ("So, um, I think, uh, this went well.", {"um": 1, "uh": 1}),
        ("那个,就是,我觉得这个项目做得还不错。", {"那个": 1, "就是": 1, "这个": 1}),
        ("I completed the project on time.", {}),
    ],
)
def test_filler_word_counting(tmp_path, transcript, expected):
    path = _write_wav(tmp_path, "filler.wav", _silence(1.0))
    result = prosody.analyze(path, transcript=transcript)
    assert result.filler_words == expected
    assert result.filler_word_count == sum(expected.values())
