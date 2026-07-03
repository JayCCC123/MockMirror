import io

import numpy as np
import soundfile as sf


def _silent_wav_bytes(duration_sec: float = 1.0, sr: int = 16000) -> bytes:
    y = np.zeros(int(duration_sec * sr), dtype=np.float32)
    buf = io.BytesIO()
    sf.write(buf, y, sr, format="WAV")
    buf.seek(0)
    return buf.read()


def test_submit_answer_runs_full_pipeline_without_api_keys(client):
    session_resp = client.post(
        "/sessions", json={"candidate_name": "Eve", "questions": ["Tell me about yourself."]}
    )
    question_id = session_resp.json()["questions"][0]["id"]

    files = {"file": ("answer.wav", _silent_wav_bytes(), "audio/wav")}
    resp = client.post(f"/questions/{question_id}/answer", files=files)

    assert resp.status_code == 201
    data = resp.json()
    # No OPENAI_API_KEY in test env -> transcription stub -> empty transcript.
    assert data["transcript"] == ""
    assert data["duration_sec"] > 0
    # No ANTHROPIC_API_KEY in test env -> evaluation stub.
    assert data["evaluation"]["model_name"] == "stub"


def test_submit_answer_question_not_found(client):
    files = {"file": ("answer.wav", _silent_wav_bytes(), "audio/wav")}
    resp = client.post("/questions/999/answer", files=files)
    assert resp.status_code == 404
