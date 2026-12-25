import os

# Disable the local Whisper model in tests before app.config is imported —
# otherwise the suite would download model weights and run real inference.
os.environ.setdefault("WHISPER_MODEL_SIZE", "off")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.services.pipeline as pipeline_module
from app.db import Base, get_db
from app.main import app
from app.routers import answers, auth


@pytest.fixture()
def test_db(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # keep the single in-memory db alive across connections
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    # The background pipeline task opens its own session directly via
    # app.services.pipeline.SessionLocal (it runs after the request-scoped
    # session from get_db is closed) — point it at the same test engine.
    monkeypatch.setattr(pipeline_module, "SessionLocal", TestingSessionLocal)

    monkeypatch.setattr(auth, "_limiter", auth.FixedWindowRateLimiter(auth.MemoryStorage()))
    monkeypatch.setattr(answers.settings, "storage_dir", tmp_path)
    yield TestingSessionLocal
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture()
def anonymous(test_db):
    # Avoid entering lifespan, which uses the real database engine.
    return TestClient(app, base_url="https://testserver", headers={"X-MockMirror": "1"})


@pytest.fixture()
def client(anonymous):
    response = anonymous.post("/auth/register", json={
        "email": "owner@example.com", "password": "local-only-test-password",
    })
    assert response.status_code == 201, response.text
    return anonymous
