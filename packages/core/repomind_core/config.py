"""Typed application settings loaded from REPOMIND_ environment variables."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
Environment = Literal["development", "test", "staging", "production"]

DEFAULT_CORS_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]


class Settings(BaseSettings):
    """Runtime settings shared by the API, workers and maintenance commands."""

    model_config = SettingsConfigDict(
        env_prefix="REPOMIND_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: Environment = "development"
    log_level: LogLevel = "INFO"
    log_json: bool = True
    database_url: str = "postgresql+asyncpg://repomind:repomind_local_dev@localhost:5432/repomind"
    redis_url: str = "redis://localhost:6379/0"
    auth_secret_key: str = "dev-only-change-me"
    auth_access_token_minutes: int = Field(default=15, ge=1, le=120)
    auth_refresh_token_days: int = Field(default=30, ge=1, le=90)
    auth_verification_token_hours: int = Field(default=24, ge=1, le=168)
    auth_password_reset_token_hours: int = Field(default=1, ge=1, le=24)
    cors_origins: list[str] = Field(default_factory=lambda: list(DEFAULT_CORS_ORIGINS))
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    health_check_timeout_seconds: float = Field(default=2.0, gt=0, le=30)
    github_webhook_secret: str | None = None
    ingestion_worker_enabled: bool = True
    ingestion_worker_poll_seconds: float = Field(default=2.0, gt=0.1, le=60)

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_log_level(cls, value: object) -> object:
        if isinstance(value, str):
            return value.upper()
        return value

    @field_validator("auth_secret_key")
    @classmethod
    def validate_auth_secret_key(cls, value: str, info: ValidationInfo) -> str:
        env = info.data.get("environment", "development")
        if env in ("staging", "production") and (value == "dev-only-change-me" or len(value) < 32):
            raise ValueError("auth_secret_key must be set to a strong value in staging/production")
        return value

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if value.startswith("postgresql+asyncpg://"):
            return value
        if value.startswith("sqlite+aiosqlite://"):
            return value
        raise ValueError(
            "database_url must use the postgresql+asyncpg:// or sqlite+aiosqlite:// scheme"
        )

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, value: str) -> str:
        if not value.startswith(("redis://", "rediss://", "unix://")):
            raise ValueError("redis_url must use redis://, rediss:// or unix://")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings instance."""

    return Settings()
