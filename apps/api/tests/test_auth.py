import hashlib
import io
import wave
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text

from app.db import initialize_schema
from app.main import app
from app.models import LoginSession, PracticeSession, User

CREDENTIALS = {"email": "Owner@example.com", "password": "local-only-test-password"}
COOKIE = "__Host-mockmirror_session"


def upload(sample=b"\0\0"):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", ""))
        audio.writeframes(sample * 16000)
    return {"file": ("answer.wav", buf.getvalue(), "audio/wav")}


def test_auth_session_lifecycle_and_expiry(anonymous, test_db):
    client = anonymous
    response = client.post("/auth/register", json=CREDENTIALS)
    assert response.status_code == 201
    assert response.json() == {"email": "owner@example.com"}
    cookie = response.headers["set-cookie"].lower()
    assert all(flag in cookie for flag in ("httponly", "secure", "samesite=lax", "max-age="))
    token = client.cookies[COOKIE]
    with test_db() as db:
        user = db.scalar(select(User))
        assert user.password_hash.startswith("$argon2id$")
        assert db.scalar(select(LoginSession)).token_hash == hashlib.sha256(token.encode()).hexdigest()

    assert client.get("/auth/me").json() == response.json()
    assert client.post("/auth/logout").status_code == 204
    assert COOKIE not in client.cookies
    client.cookies.set(COOKIE, token)
    assert client.get("/auth/me").status_code == 401
    client.cookies.clear()
    assert client.post("/auth/login", json=CREDENTIALS).status_code == 200
    assert client.cookies[COOKIE] != token
    with test_db() as db:
        db.scalar(select(LoginSession)).expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    assert client.get("/sessions").status_code == 401
    assert client.get("/auth/me").status_code == 401


def test_invalid_credentials_and_rate_limit(anonymous):
    bad = {"password": "do-not-echo-me", "email": "bad"}
    response = anonymous.post("/auth/register", json=bad)
    assert response.status_code == 422 and bad["password"] not in response.text
    short = dict(CREDENTIALS, password="short")
    assert anonymous.post("/auth/register", json=short).status_code == 422
    assert anonymous.post("/auth/register", json=CREDENTIALS).status_code == 201
    duplicate = dict(CREDENTIALS, email="OWNER@example.com")
    assert anonymous.post("/auth/register", json=duplicate).status_code == 409
    anonymous.post("/auth/logout")
    invalid = anonymous.post("/auth/login", json=short)
    unknown = anonymous.post("/auth/login", json=dict(short, email="nobody@example.com"))
    assert invalid.status_code == unknown.status_code == 401
    assert invalid.json() == unknown.json()
    assert anonymous.get("/auth/me").status_code == 401
    for _ in range(16):
        response = anonymous.post("/auth/register", json=short)
    assert response.status_code == 429


def test_rejects_cross_origin_or_simple_writes(client):
    assert client.post("/auth/logout", headers={"Origin": "https://other.example"}).status_code == 403
    client.headers.pop("X-MockMirror")
    assert client.post("/auth/logout").status_code == 403
    assert client.get("/auth/me").status_code == 200


def test_anonymous_cannot_access_practice_data(anonymous):
    assert anonymous.get("/health").status_code == 200
    for path in ("/sessions", "/sessions/1", "/dashboard", "/questions/1/answer", "/answers/1/audio"):
        assert anonymous.get(path).status_code == 401
    assert anonymous.post("/sessions", json={"candidate_name": "X"}).status_code == 401
    assert anonymous.post("/questions/1/answer", files=upload()).status_code == 401


def test_two_accounts_cannot_read_or_replace_each_others_answers(client):
    other = TestClient(app, base_url="https://testserver", headers={"X-MockMirror": "1"})
    second = dict(CREDENTIALS, email="second@example.com")
    assert other.post("/auth/register", json=second).status_code == 201
    records = []
    for actor, sample in ((client, b"\0\0"), (other, b"\x01\0")):
        created = actor.post("/sessions", json={
            "candidate_name": "Same name", "candidate_email": second["email"],
            "owner_id": 2, "questions": ["Q1"],
        }).json()
        answer_url = f"/questions/{created['questions'][0]['id']}/answer"
        files = upload(sample)
        result = actor.post(answer_url, files=files)
        assert result.status_code == 202
        audio_url = f"/answers/{result.json()['id']}/audio"
        records.append((created["id"], answer_url, audio_url, files["file"][1]))

    for index, (owner, stranger) in enumerate(((client, other), (other, client))):
        session_id, answer_url, audio_url, content = records[index]
        detail = f"/sessions/{session_id}"
        assert [s["id"] for s in owner.get("/sessions?candidate_name=Same%20name").json()] == [session_id]
        assert [p["session_id"] for p in owner.get("/dashboard").json()["points"]] == [session_id]
        assert owner.get(detail).json()["questions"][0]["answer"]["evaluation"]
        assert owner.get(answer_url).json()["status"] == "done"
        email = owner.get("/auth/me").json()["email"]
        assert stranger.get("/sessions", params={"candidate_email": email}).json() == []
        assert stranger.get("/dashboard", params={"candidate_email": email}).status_code == 404
        for path in (detail, answer_url, audio_url):
            assert stranger.get(path).status_code == 404
        assert stranger.post(answer_url, files=upload()).status_code == 404
        headers = {"Range": "bytes=0-15"}
        assert stranger.get(audio_url, headers=headers).status_code == 404
        assert owner.get(audio_url, headers=headers).status_code == 206
        playback = owner.get(audio_url)
        assert "no-store" in playback.headers["cache-control"]
        assert playback.content == content


def test_matching_email_does_not_claim_legacy_data(client, test_db):
    with test_db() as db:
        session = PracticeSession(candidate_name="Legacy", candidate_email="owner@example.com")
        db.add(session)
        db.commit()
        session_id = session.id
    assert client.get("/sessions").json() == []
    assert client.get(f"/sessions/{session_id}").status_code == 404
    assert client.get("/dashboard").json()["points"] == []


def test_migration_is_repeatable_and_leaves_existing_sessions_unowned():
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE practice_sessions (id INTEGER PRIMARY KEY)"))
        conn.execute(text("INSERT INTO practice_sessions (id) VALUES (7)"))
    initialize_schema(engine)
    initialize_schema(engine)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT id, owner_id FROM practice_sessions")).all() == [(7, None)]
        assert inspect(conn).get_foreign_keys("practice_sessions")[0]["referred_table"] == "users"
