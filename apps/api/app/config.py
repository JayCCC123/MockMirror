from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://mockmirror:mockmirror@localhost:5432/mockmirror"

    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # "claude" or "gpt-4o" — which model powers evaluation
    eval_provider: str = "claude"
    eval_model: str = "claude-sonnet-4-6"

    storage_dir: Path = Path(__file__).resolve().parent.parent / "storage" / "audio"

    cors_origins: list[str] = ["http://localhost:3000"]

    def __init__(self, **values):
        super().__init__(**values)
        self.storage_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
