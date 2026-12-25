"""Settings loading and validation tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from repomind_core.config import Settings


def test_settings_reads_prefixed_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REPOMIND_LOG_LEVEL", "debug")
    monkeypatch.setenv("REPOMIND_LOG_JSON", "false")
    monkeypatch.setenv("REPOMIND_CORS_ORIGINS", '["https://repomind.example"]')
    monkeypatch.setenv("REPOMIND_DB_POOL_SIZE", "9")

    settings = Settings(_env_file=None)

    assert settings.log_level == "DEBUG"
    assert settings.log_json is False
    assert settings.cors_origins == ["https://repomind.example"]
    assert settings.db_pool_size == 9


def test_non_async_database_url_is_rejected() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+asyncpg://"):
        Settings(_env_file=None, database_url="postgresql://user:pass@localhost/repomind")


def test_invalid_redis_url_is_rejected() -> None:
    with pytest.raises(ValidationError, match="redis://"):
        Settings(_env_file=None, redis_url="http://localhost:6379/0")


def test_pool_size_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, db_pool_size=0)
