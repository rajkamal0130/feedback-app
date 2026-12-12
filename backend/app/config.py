"""Application settings loaded from environment variables / .env."""

import logging
from functools import cached_property
from typing import Annotated, Any, Literal, Self

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

logger = logging.getLogger(__name__)

DEFAULT_DATABASE_URL = "postgresql://feedbackhub:feedbackhub@localhost:5432/feedbackhub"
DEFAULT_SECRET_KEY = "dev-insecure-secret-key-change-me"
MIN_SECRET_KEY_LENGTH = 32
# Well-known placeholder values (defaults, docs, .env.example) that must never sign real tokens.
INSECURE_SECRET_KEYS: frozenset[str] = frozenset(
    {
        DEFAULT_SECRET_KEY,
        "change-me-in-production",
        "your-secret-key-change-in-production",
        "your-secret-key",
        "change-me",
        "dev-secret-key-change-me",
    }
)
DEVELOPMENT_ENVIRONMENTS: frozenset[str] = frozenset(
    {"development", "dev", "local", "test", "testing"}
)


def normalize_database_url(url: str) -> str:
    """Force the psycopg (v3) SQLAlchemy driver for ``postgresql://`` / ``postgres://`` URLs."""
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


class Settings(BaseSettings):
    """Typed application configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    DATABASE_URL: str = DEFAULT_DATABASE_URL
    SECRET_KEY: str = DEFAULT_SECRET_KEY
    ALGORITHM: Literal["HS256", "HS384", "HS512"] = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    FRONTEND_URL: str = "http://localhost:5173"
    # Accepts a JSON list or a comma-separated string in the environment.
    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    PUBLIC_FEEDBACK_RATE_LIMIT: str = "10/minute"
    # Per-project cap on public submissions, regardless of client IP.
    PUBLIC_FEEDBACK_PER_PROJECT_RATE_LIMIT: str = "200/hour"
    AUTH_RATE_LIMIT: str = "5/minute"
    # SPAs refresh access tokens often (several tabs, wake from sleep), so this is looser.
    REFRESH_RATE_LIMIT: str = "30/minute"
    # slowapi/limits storage, e.g. "redis://redis:6379/0" when running several workers.
    RATE_LIMIT_STORAGE_URI: str = "memory://"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> Any:
        """Allow CORS_ORIGINS to be given as JSON list or comma-separated string."""
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                import json

                return json.loads(stripped)
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def _require_strong_secret_outside_development(self) -> Self:
        """Refuse to start outside development/test with a placeholder or short SECRET_KEY."""
        if self.is_development:
            return self
        if self.SECRET_KEY in INSECURE_SECRET_KEYS:
            raise ValueError(
                f"SECRET_KEY is a known placeholder value (ENVIRONMENT={self.ENVIRONMENT!r}). "
                "Generate one with: openssl rand -hex 32"
            )
        if len(self.SECRET_KEY) < MIN_SECRET_KEY_LENGTH:
            raise ValueError(
                f"SECRET_KEY must be at least {MIN_SECRET_KEY_LENGTH} characters "
                f"(ENVIRONMENT={self.ENVIRONMENT!r}). Generate one with: openssl rand -hex 32"
            )
        return self

    @property
    def is_development(self) -> bool:
        """True when running in a local development or test environment."""
        return self.ENVIRONMENT.lower() in DEVELOPMENT_ENVIRONMENTS

    @cached_property
    def sqlalchemy_database_url(self) -> str:
        """DATABASE_URL normalised to use the psycopg (v3) SQLAlchemy driver."""
        return normalize_database_url(self.DATABASE_URL)


settings = Settings()
