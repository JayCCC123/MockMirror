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


@pytest.fixture()
def client(monkeypatch):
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

    # Plain TestClient (no "with" block) so the real-Postgres startup event
    # never fires — tests run fully against the in-memory sqlite engine above.
    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()
