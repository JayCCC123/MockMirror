import io

import av
import numpy as np
import pytest
import soundfile as sf


def _silent_wav_bytes(duration_sec: float = 1.0, sr: int = 16000) -> bytes:
    y = np.zeros(int(duration_sec * sr), dtype=np.float32)
    buf = io.BytesIO()
    sf.write(buf, y, sr, format="WAV")
    buf.seek(0)
    return buf.read()


def _live_webm_bytes() -> bytes:
    # Like MediaRecorder, write Opus without a seekable container duration.
    buf = io.BytesIO()
    with av.open(buf, "w", format="webm", options={"live": "1"}) as container:
        stream = container.add_stream("libopus", rate=48000)
        stream.layout = "mono"
        frame = av.AudioFrame.from_ndarray(np.zeros((1, 48000), dtype=np.int16), layout="mono")
        frame.sample_rate = 48000
        for packet in stream.encode(frame):
            container.mux(packet)
        for packet in stream.encode(None):
            container.mux(packet)
    return buf.getvalue()


def _create_question(client, questions=None) -> int:
    session_resp = client.post(
        "/sessions",
        json={"candidate_name": "Eve", "questions": questions or ["Tell me about yourself."]},
    )
    return session_resp.json()["questions"][0]["id"]


def test_submit_answer_runs_full_pipeline_without_api_keys(client):
    question_id = _create_question(client)

    files = {"file": ("answer.wav", _silent_wav_bytes(), "audio/wav")}
    resp = client.post(f"/questions/{question_id}/answer", files=files)

    # 202: pipeline runs in the background, not synchronously in the request.
    assert resp.status_code == 202
    assert resp.json()["status"] == "pending"

    # TestClient runs BackgroundTasks to completion before returning control here,
    # so the follow-up poll already reflects the finished (or failed) pipeline.
    poll = client.get(f"/questions/{question_id}/answer")
    assert poll.status_code == 200
    data = poll.json()
    assert data["status"] == "done"
    # WHISPER_MODEL_SIZE=off in test env -> transcription stub -> empty transcript.
    assert data["transcript"] == ""
    assert data["duration_sec"] > 0
    assert data["evaluation"]["weak_sentence"] == ""
    # No ANTHROPIC_API_KEY in test env -> evaluation stub.
    assert data["evaluation"]["model_name"] == "stub"


def test_live_webm_runs_pipeline_and_preserves_playback(client):
    question_id = _create_question(client)
    clip = _live_webm_bytes()
    with av.open(io.BytesIO(clip)) as container:
        assert container.duration is None
    url = f"/questions/{question_id}/answer"
    resp = client.post(url, files={"file": ("answer.webm", clip, "audio/webm;codecs=opus")})
    assert resp.status_code == 202, resp.text
    answer = client.get(url).json()
    assert answer["status"] == "done", answer["error_message"]
    assert answer["duration_sec"] == pytest.approx(1.0, abs=0.02)

    playback = f"/answers/{answer['id']}/audio"
    audio = client.get(playback)
    assert audio.headers["content-type"] == "audio/webm"
    assert audio.content == clip
    partial = client.get(playback, headers={"Range": "bytes=10-29"})
    assert partial.status_code == 206
    assert partial.content == clip[10:30]


def test_live_webm_duration_limit_preserves_previous_answer(client, monkeypatch):
    from app.routers import answers as answers_router

    url = f"/questions/{_create_question(client)}/answer"
    original = client.post(url, files={"file": ("answer.wav", _silent_wav_bytes(0.25), "audio/wav")})
    monkeypatch.setattr(answers_router, "MAX_DURATION_SEC", 0.5)
    resp = client.post(url, files={"file": ("answer.webm", _live_webm_bytes(), "audio/webm")})
    assert resp.status_code == 400
    assert "max" in resp.json()["detail"]
    assert client.get(url).json()["id"] == original.json()["id"]


@pytest.mark.parametrize("contents", [b"bad webm data", _silent_wav_bytes(0.25)])
def test_rejects_invalid_or_mislabeled_webm(client, contents):
    url = f"/questions/{_create_question(client)}/answer"
    resp = client.post(url, files={"file": ("answer.webm", contents, "audio/webm")})
    assert resp.status_code == 400
    assert client.get(url).status_code == 404


def test_submit_answer_question_not_found(client):
    files = {"file": ("answer.wav", _silent_wav_bytes(), "audio/wav")}
    resp = client.post("/questions/999/answer", files=files)
    assert resp.status_code == 404


def test_get_answer_before_any_submission_is_404(client):
    question_id = _create_question(client)
    resp = client.get(f"/questions/{question_id}/answer")
    assert resp.status_code == 404


def test_submit_answer_rejects_unsupported_extension(client):
    question_id = _create_question(client)
    files = {"file": ("answer.txt", b"not audio", "text/plain")}
    resp = client.post(f"/questions/{question_id}/answer", files=files)
    assert resp.status_code == 400
    assert "Unsupported audio format" in resp.json()["detail"]


def test_submit_answer_rejects_empty_file(client):
    question_id = _create_question(client)
    files = {"file": ("answer.wav", b"", "audio/wav")}
    resp = client.post(f"/questions/{question_id}/answer", files=files)
    assert resp.status_code == 400
    assert "empty" in resp.json()["detail"]


def test_submit_answer_rejects_oversized_file(client, monkeypatch):
    from app.routers import answers as answers_router

    monkeypatch.setattr(answers_router, "MAX_AUDIO_BYTES", 10)
    question_id = _create_question(client)

    files = {"file": ("answer.wav", _silent_wav_bytes(), "audio/wav")}
    resp = client.post(f"/questions/{question_id}/answer", files=files)
    assert resp.status_code == 400
    assert "too large" in resp.json()["detail"]


def test_submit_answer_rejects_unparseable_audio(client):
    question_id = _create_question(client)
    files = {"file": ("answer.wav", b"garbage-not-real-audio-bytes", "audio/wav")}
    resp = client.post(f"/questions/{question_id}/answer", files=files)
    assert resp.status_code == 400
    assert "valid audio file" in resp.json()["detail"]


def test_submit_answer_rejects_too_long_audio(client, monkeypatch):
    from app.routers import answers as answers_router

    monkeypatch.setattr(answers_router, "MAX_DURATION_SEC", 0.5)
    question_id = _create_question(client)

    files = {"file": ("answer.wav", _silent_wav_bytes(duration_sec=1.0), "audio/wav")}
    resp = client.post(f"/questions/{question_id}/answer", files=files)
    assert resp.status_code == 400
    assert "max 0s" in resp.json()["detail"] or "max 0" in resp.json()["detail"]


def test_resubmitting_answer_replaces_previous_one(client):
    question_id = _create_question(client)
    files = {"file": ("answer.wav", _silent_wav_bytes(duration_sec=1.0), "audio/wav")}
    client.post(f"/questions/{question_id}/answer", files=files)

    files2 = {"file": ("answer.wav", _silent_wav_bytes(duration_sec=2.0), "audio/wav")}
    client.post(f"/questions/{question_id}/answer", files=files2)

    # Only the second (2s) answer should remain for this question, not both.
    poll = client.get(f"/questions/{question_id}/answer")
    assert poll.json()["duration_sec"] == pytest.approx(2.0, abs=0.05)


def test_get_answer_audio_returns_file(client):
    question_id = _create_question(client)
    files = {"file": ("answer.wav", _silent_wav_bytes(), "audio/wav")}
    submit = client.post(f"/questions/{question_id}/answer", files=files)
    answer_id = submit.json()["id"]

    resp = client.get(f"/answers/{answer_id}/audio")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "audio/wav"
    assert len(resp.content) > 0


def test_get_answer_audio_404_for_unknown_answer(client):
    resp = client.get("/answers/999/audio")
    assert resp.status_code == 404
