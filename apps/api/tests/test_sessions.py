def test_create_session_with_explicit_questions(client):
    resp = client.post(
        "/sessions",
        json={
            "candidate_name": "Alice",
            "job_title": "Backend Engineer",
            "jd_text": "Build scalable APIs.",
            "questions": ["Tell me about yourself.", "Describe a tough bug you fixed."],
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["candidate_name"] == "Alice"
    assert len(data["questions"]) == 2
    assert data["questions"][0]["source"] == "user"


def test_create_session_generates_default_questions_without_llm_key(client):
    resp = client.post("/sessions", json={"candidate_name": "Bob"})
    assert resp.status_code == 201
    data = resp.json()
    assert len(data["questions"]) == 5
    assert data["questions"][0]["source"] == "generated"


def test_get_session_not_found(client):
    resp = client.get("/sessions/999")
    assert resp.status_code == 404


def test_list_sessions_filters_by_candidate(client):
    client.post("/sessions", json={"candidate_name": "Carol", "questions": ["Q1"]})
    client.post("/sessions", json={"candidate_name": "Dave", "questions": ["Q1"]})

    resp = client.get("/sessions", params={"candidate_name": "Carol"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["candidate_name"] == "Carol"
    assert data[0]["question_count"] == 1
    assert data[0]["answered_count"] == 0


def test_list_sessions_prefers_email_over_name_when_both_given(client):
    # Two "Carol"s, distinguished only by email — candidate_name alone would collide.
    client.post(
        "/sessions",
        json={"candidate_name": "Carol", "candidate_email": "carol@a.com", "questions": ["Q1"]},
    )
    client.post(
        "/sessions",
        json={"candidate_name": "Carol", "candidate_email": "carol@b.com", "questions": ["Q1"]},
    )

    resp = client.get("/sessions", params={"candidate_name": "Carol", "candidate_email": "carol@b.com"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["candidate_email"] == "carol@b.com"
