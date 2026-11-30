"""
config.py — Centralized Environment Configuration
===================================================
All environment variables, API keys, and tunable constants are loaded here
via Pydantic BaseSettings. Values are read from a `.env` file at the backend root.
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ── Redis ───────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Celery ──────────────────────────────────────────────────────────
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"

    # ── Groq API ────────────────────────────────────────────────────────
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.1-8b-instant"

    # ── Semantic Scholar ────────────────────────────────────────────────
    # Optional — unauthenticated access works but has lower rate limits.
    SEMANTIC_SCHOLAR_API_KEY: str = ""

    # ── SPECTER2 Model ──────────────────────────────────────────────────
    SPECTER2_BASE_MODEL: str = "allenai/specter2_base"
    SPECTER2_ADAPTER: str = "allenai/specter2"

    # ── Thresholds ──────────────────────────────────────────────────────
    TIER1_THRESHOLD: float = 0.85   # Macro: Abstract vs. Abstract
    TIER2_THRESHOLD: float = 0.80   # Micro: Claim vs. Abstract

    # ── Semantic Scholar query limits ───────────────────────────────────
    SEARCH_LIMIT: int = 30  # Increased to 30 to cast a wider net for foundational papers

    # ── Redis TTL (statelessness guarantee) ─────────────────────────────
    REDIS_TTL_SECONDS: int = 900  # 15 minutes

    # ── CORS ────────────────────────────────────────────────────────────
    FRONTEND_ORIGIN: str = "http://localhost:3000"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache()
def get_settings() -> Settings:
    """Cached singleton — avoids re-parsing .env on every call."""
    return Settings()
