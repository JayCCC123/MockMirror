from sqlalchemy import Engine, create_engine, inspect, make_url, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings

settings = get_settings()


def create_db_engine(database_url: str) -> Engine:
    url = make_url(database_url)
    if url.drivername == "postgres":
        url = url.set(drivername="postgresql+psycopg2")
    if url.get_backend_name() == "postgresql":
        return create_engine(url, pool_pre_ping=True, pool_timeout=5, connect_args={"connect_timeout": 5})
    return create_engine(url, pool_pre_ping=True)


engine = create_db_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def initialize_schema(bind: Engine) -> None:
    """Create new tables and upgrade databases created before account ownership."""
    with bind.begin() as connection:
        if bind.dialect.name == "postgresql":
            # Serialize startup migrations across API workers.
            connection.execute(text("SELECT pg_advisory_xact_lock(61421309)"))
        Base.metadata.create_all(bind=connection)
        columns = inspect(connection).get_columns("practice_sessions")
        if not any(column["name"] == "owner_id" for column in columns):
            connection.execute(text(
                "ALTER TABLE practice_sessions ADD COLUMN owner_id INTEGER REFERENCES users(id)"
            ))
            connection.execute(text(
                "CREATE INDEX ix_practice_sessions_owner_id ON practice_sessions (owner_id)"
            ))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
