"""
engine.py — Async SQLAlchemy engine from DATABASE_URL
========================================================
DATABASE_URL keeps its plain form (postgresql://user:pass@host/db) so the same
value works for LangGraph's checkpointer (psycopg); SQLAlchemy gets it with the
asyncpg driver selected.
"""

from __future__ import annotations

import json

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

_ASYNC_DRIVER = "postgresql+asyncpg://"
_PLAIN_SCHEMES = ("postgresql://", "postgres://")


def to_async_url(database_url: str) -> str:
    """postgresql://… or postgres://… → postgresql+asyncpg://… (already-qualified URLs unchanged)."""
    for scheme in _PLAIN_SCHEMES:
        if database_url.startswith(scheme):
            return _ASYNC_DRIVER + database_url[len(scheme):]
    return database_url


def _json_serializer(value: object) -> str:
    # same behaviour as before: non-JSON values (e.g. datetimes in message data) become strings
    return json.dumps(value, default=str)


def create_engine(database_url: str, pool_min_size: int = 1, pool_max_size: int = 10) -> AsyncEngine:
    """Pool keeps `pool_min_size` connections and opens up to `pool_max_size` under load."""
    return create_async_engine(
        to_async_url(database_url),
        pool_size=pool_min_size,
        max_overflow=max(pool_max_size - pool_min_size, 0),
        pool_pre_ping=True,
        json_serializer=_json_serializer,
    )
