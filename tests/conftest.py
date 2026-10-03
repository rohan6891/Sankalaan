"""Shared pytest fixtures."""

import pytest

from app.config import Settings, get_settings

# Every env var the Settings object can read — cleared so the developer's
# shell or backend/.env never leaks into a test.
_SETTINGS_ENV_VARS = [
    "GROQ_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY",
    "DATABASE_URL", "MINIO_ACCESS_KEY", "MINIO_SECRET_KEY",
]


@pytest.fixture
def clean_env(monkeypatch):
    """Remove secrets and any GROUP__FIELD overrides from the environment."""
    import os

    for name in _SETTINGS_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    for name in list(os.environ):
        if "__" in name and name.split("__")[0].lower() in Settings.model_fields:
            monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield monkeypatch
    get_settings.cache_clear()


@pytest.fixture
def make_settings(clean_env):
    """Build Settings from explicit env vars only (no .env file)."""

    def _make(**env: str) -> Settings:
        for key, value in env.items():
            clean_env.setenv(key, value)
        return Settings(_env_file=None)

    return _make
