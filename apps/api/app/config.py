from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://mockmirror:mockmirror@localhost:5432/mockmirror"

    # Only needed if eval_provider == "gpt-4o". Transcription is local now.
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # "claude" | "gpt-4o" | "ollama" — which model powers evaluation.
    # For "claude"/"ollama", eval_model is the model name (e.g. claude-sonnet-4-6,
    # or qwen2.5 / llama3.1 for ollama). "gpt-4o" always uses gpt-4o.
    eval_provider: str = "claude"
    eval_model: str = "claude-sonnet-4-6"

    # Local Ollama endpoint (OpenAI-compatible), used when eval_provider=ollama.
    ollama_base_url: str = "http://localhost:11434/v1"

    # Local Whisper (faster-whisper) — no API key needed. First run downloads
    # the model weights to the HuggingFace cache, then runs fully offline.
    # Set to "off"/"none" to skip transcription (empty stub) — used in tests.
    # Sizes: tiny | base | small | medium | large-v3 (bigger = slower + better).
    whisper_model_size: str = "base"
    whisper_device: str = "cpu"  # "cuda" if a GPU is available
    whisper_compute_type: str = "int8"  # int8 is CPU-friendly; use float16 on GPU
    whisper_language: str = ""  # "" = autodetect; or "zh" / "en" to force

    storage_dir: Path = Path(__file__).resolve().parent.parent / "storage" / "audio"

    cors_origins: list[str] = ["http://localhost:3000"]

    def __init__(self, **values):
        super().__init__(**values)
        self.storage_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
