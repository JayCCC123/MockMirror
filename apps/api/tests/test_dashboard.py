import io

import numpy as np
import soundfile as sf


def _silent_wav_bytes(duration_sec: float = 1.0, sr: int = 16000) -> bytes:
    y = np.zeros(int(duration_sec * sr), dtype=np.float32)
    buf = io.BytesIO()
    sf.write(buf, y, sr, format="WAV")
    buf.seek(0)
    return buf.read()


def test_empty_dashboard_uses_current_account(client):
    resp = client.get("/dashboard")
    assert resp.status_code == 200
    assert resp.json()["points"] == []


def test_dashboard_404_for_unknown_candidate(client):
    resp = client.get("/dashboard", params={"candidate_name": "NoOneHere"})
    assert resp.status_code == 404


def test_dashboard_returns_points_for_answered_sessions(client):
    session_resp = client.post(
        "/sessions", json={"candidate_name": "Frank", "questions": ["Tell me about yourself."]}
    )
    question_id = session_resp.json()["questions"][0]["id"]

    files = {"file": ("answer.wav", _silent_wav_bytes(), "audio/wav")}
    client.post(f"/questions/{question_id}/answer", files=files)

    resp = client.get("/dashboard", params={"candidate_name": "Frank"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["candidate_name"] == "Frank"
    assert len(data["points"]) == 1
    assert data["points"][0]["session_id"] == session_resp.json()["id"]


def test_dashboard_skips_sessions_with_no_evaluated_answers(client):
    client.post("/sessions", json={"candidate_name": "Grace", "questions": ["Q1"]})
    resp = client.get("/dashboard", params={"candidate_name": "Grace"})
    # Session exists but has no answered/evaluated questions -> no points, still 200.
    assert resp.status_code == 200
    assert resp.json()["points"] == []
