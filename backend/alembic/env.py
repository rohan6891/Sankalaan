"""
Alembic environment — runs migrations with the app's own settings and models.

* URL: `config.attributes["database_url"]` (set by app.db.migrate / tests) or
  DATABASE_URL from the backend settings.
* Only the tables in `app.db.sql.tables` are managed; LangGraph's checkpoint
  tables and anything else in the database are ignored by autogenerate.
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.config import get_settings
from app.db.sql.engine import to_async_url
from app.db.sql.schema import MANAGED_TABLES
from app.db.sql.tables import Base

config = context.config
if config.config_file_name is not None and config.attributes.get("configure_logging", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _database_url() -> str:
    url = config.attributes.get("database_url")
    if url:
        return url
    secret = get_settings().database_url
    if secret is None:
        raise RuntimeError("DATABASE_URL is not set (backend/.env or the environment).")
    return secret.get_secret_value()


def _include_name(name, type_, parent_names) -> bool:
    return name in MANAGED_TABLES if type_ == "table" else True


def _configure(**kwargs) -> None:
    context.configure(target_metadata=target_metadata, include_name=_include_name, compare_type=True, **kwargs)


def run_migrations_offline() -> None:
    """Emit SQL to stdout instead of running it (alembic upgrade --sql)."""
    _configure(url=to_async_url(_database_url()), literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def _run_sync(connection) -> None:
    _configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = create_async_engine(to_async_url(_database_url()), poolclass=NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(_run_sync)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
