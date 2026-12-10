"""Application settings (environment variables with the PHISHGUARD_ prefix)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PHISHGUARD_", env_file=".env", extra="ignore")

    model_dir: Path = ROOT / "models"
    metrics_dir: Path = ROOT / "experiments" / "metrics"
    database_url: str = f"sqlite:///{(ROOT / 'data' / 'phishguard.db').as_posix()}"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    max_message_chars: int = 10_000
    max_request_bytes: int = 2_000_000
    batch_max_rows: int = 500
    batch_max_bytes: int = 1_000_000


@lru_cache
def get_settings() -> Settings:
    return Settings()
