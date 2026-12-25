"""Test defaults shared by the Python suite.

These values are applied before test modules import application settings.
Environment values already set by CI or the caller take precedence.
"""

import os

os.environ.setdefault("REPOMIND_ENVIRONMENT", "test")
os.environ.setdefault(
    "REPOMIND_DATABASE_URL",
    "postgresql+asyncpg://repomind:test@localhost:5432/repomind_test",
)
os.environ.setdefault("REPOMIND_REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("REPOMIND_LOG_LEVEL", "INFO")
os.environ.setdefault("REPOMIND_LOG_JSON", "true")
