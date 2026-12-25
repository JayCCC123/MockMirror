import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import create_db_engine


def test_readiness_checks_schema_without_requiring_a_login(anonymous, test_db):
    assert anonymous.get("/ready").json() == {"status": "ready"}
    with test_db() as db:
        db.execute(text("ALTER TABLE practice_sessions RENAME COLUMN owner_id TO old_owner_id"))
        db.commit()
    assert anonymous.get("/ready").status_code == 503
    assert anonymous.get("/health").status_code == 200


def test_failed_database_probe_is_generic_and_recoverable(anonymous, monkeypatch):
    def unavailable(*args, **kwargs):
        raise OperationalError("query", {}, RuntimeError("private connection details"))

    with monkeypatch.context() as patch:
        patch.setattr(Session, "execute", unavailable)
        response = anonymous.get("/ready")
        assert response.status_code == 503
        assert response.json() == {"detail": "Database not ready"}
    assert anonymous.get("/ready").status_code == 200


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg2"])
def test_postgres_connection_urls(scheme):
    engine = create_db_engine(f"{scheme}://test:p%40ss@db.internal:5432/mockmirror?sslmode=require")
    assert engine.dialect.name == "postgresql"
    assert engine.url.password == "p@ss"
    assert engine.url.query["sslmode"] == "require"
    engine.dispose()
