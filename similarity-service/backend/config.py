"""
config.py — Centralized Environment Configuration
===================================================
All environment variables, API keys, and tunable constants are loaded here
via Pydantic BaseSettings. Values are read from a `.env` file at the backend root.
"""

from pydantic import Field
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
    # Minimum gap between ANY two Semantic Scholar requests (all endpoints,
    # retries included). A key allows 1 request/second, so stay just above 1.0.
    SEMANTIC_SCHOLAR_REQUEST_DELAY_SECONDS: float = Field(1.1, ge=0)
    # On HTTP 429: retry up to this many attempts in total, waiting
    # backoff × attempt seconds before each retry (3 s, 6 s, 9 s, ...).
    SEMANTIC_SCHOLAR_MAX_RETRIES: int = Field(5, ge=1)
    SEMANTIC_SCHOLAR_RETRY_BACKOFF_SECONDS: float = Field(3.0, ge=0)

    # ── SPECTER2 Model ──────────────────────────────────────────────────
    SPECTER2_BASE_MODEL: str = "allenai/specter2_base"
    SPECTER2_ADAPTER: str = "allenai/specter2"  # proximity adapter: paper ↔ paper (Tier 1)
    # ad-hoc query adapter: short text (a claim) ↔ paper (Tier 2); see the SPECTER2 model card
    SPECTER2_QUERY_ADAPTER: str = "allenai/specter2_adhoc_query"

    # ── Thresholds ──────────────────────────────────────────────────────
    TIER1_THRESHOLD: float = 0.85   # Macro: Abstract vs. Abstract
    TIER2_THRESHOLD: float = 0.80   # Micro: Claim vs. Abstract
    # NOTE: both thresholds predate the pooling / adapter fixes and must be
    # re-calibrated on a labelled evaluation set (plan milestone M7).

    # ── Self-match exclusion ────────────────────────────────────────────
    # Leave out candidates that are the uploaded paper itself (published
    # version, preprint) — otherwise Tier 1 always flags it at ~99%.
    EXCLUDE_SELF_MATCHES: bool = True
    SELF_MATCH_TITLE_SIMILARITY: float = 0.90  # normalised-title similarity ratio

    # ── Semantic Scholar query limits ───────────────────────────────────
    SEARCH_LIMIT: int = 30  # Increased to 30 to cast a wider net for foundational papers

    # ── Redis TTL (statelessness guarantee) ─────────────────────────────
    REDIS_TTL_SECONDS: int = 900  # 15 minutes

    # ── CORS: browser origins allowed to call this API (JSON list in env) ──
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # extra="ignore": unknown keys in .env (e.g. a retired setting) must not crash startup
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


@lru_cache()
def get_settings() -> Settings:
    """Cached singleton — avoids re-parsing .env on every call."""
    return Settings()
