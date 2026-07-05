from pathlib import Path

from app.services import transcription


def test_transcribe_returns_empty_stub_when_disabled(monkeypatch):
    # conftest sets WHISPER_MODEL_SIZE=off, so the cached settings already
    # report the model as disabled — transcription must not touch the model.
    def boom(*args, **kwargs):
        raise AssertionError("_get_model should not be called when Whisper is off")

    monkeypatch.setattr(transcription, "_get_model", boom)
    result = transcription.transcribe(Path("/nonexistent.wav"))

    assert result.text == ""
    assert result.duration_sec == 0.0
    assert result.segments == []


def test_transcribe_uses_local_model_and_joins_segments(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "whisper_model_size", "base")

    class FakeSegment:
        def __init__(self, start, end, text):
            self.start = start
            self.end = end
            self.text = text

    class FakeInfo:
        duration = 3.2

    class FakeModel:
        def transcribe(self, path, language=None):
            segs = [FakeSegment(0.0, 1.5, "Hello "), FakeSegment(1.5, 3.2, "world.")]
            return iter(segs), FakeInfo()

    monkeypatch.setattr(transcription, "_get_model", lambda *a, **k: FakeModel())

    result = transcription.transcribe(Path("/whatever.wav"))

    assert result.text == "Hello world."
    assert result.duration_sec == 3.2
    assert len(result.segments) == 2
