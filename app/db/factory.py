"""
factory.py — Build the Configured Database Repository
========================================================
Backend is selected by `settings.database.backend`. To add one:
implement BaseDatabaseRepository and register a builder below.
"""

from __future__ import annotations

from typing import Callable

from app.config import Settings
from app.db.base import BaseDatabaseRepository


def _build_memory(settings: Settings) -> BaseDatabaseRepository:
    from app.db.memory import InMemoryRepository

    return InMemoryRepository()


def _build_postgres(settings: Settings) -> BaseDatabaseRepository:
    from app.db.postgres import PostgresRepository

    if not settings.database_url:
        raise ValueError(
            "Database backend is 'postgres' but DATABASE_URL is not set in backend/.env."
        )
    return PostgresRepository(
        database_url=settings.database_url.get_secret_value(),
        pool_min_size=settings.database.pool_min_size,
        pool_max_size=settings.database.pool_max_size,
    )


_BUILDERS: dict[str, Callable[[Settings], BaseDatabaseRepository]] = {
    "memory": _build_memory,
    "postgres": _build_postgres,
}


def build_repository(settings: Settings) -> BaseDatabaseRepository:
    """Instantiate (but do not connect) the configured repository."""
    return _BUILDERS[settings.database.backend](settings)
