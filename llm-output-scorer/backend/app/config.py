"""Runtime configuration, read from environment variables (or a local .env file)."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # SQLAlchemy URL. SQLite by default; any SQLAlchemy-supported database works.
    database_url: str = "sqlite:///./data/scorer.db"

    # "hf"   -> real Hugging Face models (needs torch + transformers + internet on first run)
    # "fake" -> deterministic stand-ins for UI demos and CI. NOT real scores.
    model_backend: Literal["hf", "fake"] = "hf"

    # Comma-separated scorer names, see app.scoring.registry.AVAILABLE
    enabled_scorers: str = "vectara,toxicity"

    rate_limit_per_minute: int = Field(default=60, ge=1)
    # Only enable behind a reverse proxy you control (e.g. the bundled nginx),
    # otherwise clients can spoof the header and dodge the limit.
    trust_forwarded_for: bool = False

    cors_origins: str = "http://localhost:5173,http://localhost:8080"

    @property
    def scorer_names(self) -> list[str]:
        return [name.strip().lower() for name in self.enabled_scorers.split(",") if name.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
