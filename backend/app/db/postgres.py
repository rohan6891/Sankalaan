"""
postgres.py — PostgreSQL repository (asyncpg)
================================================
Metadata only — document files live in object storage (MinIO/local).
Nested values (message data, version artifacts) are stored as JSONB.
"""

from __future__ import annotations

import json
from typing import Any, Optional

import asyncpg

from app.db.base import WorkspaceRepository
from app.db.models import ChatMessage, DocumentVersion, Session, SessionStatus, _now

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS workspace_sessions (
    id                 TEXT PRIMARY KEY,
    title              TEXT NOT NULL,
    journal_id         TEXT NOT NULL,
    article_type       TEXT NOT NULL,
    status             TEXT NOT NULL,
    active_run_id      TEXT,
    current_version_id TEXT,
    created_at         TIMESTAMPTZ NOT NULL,
    updated_at         TIMESTAMPTZ NOT NULL
);
CREATE TABLE IF NOT EXISTS chat_messages (
    id          TEXT PRIMARY KEY,
    session_id  TEXT NOT NULL REFERENCES workspace_sessions(id) ON DELETE CASCADE,
    role        TEXT NOT NULL,
    content     TEXT NOT NULL,
    data        JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at  TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS chat_messages_session_idx ON chat_messages (session_id, created_at);
CREATE TABLE IF NOT EXISTS document_versions (
    id               TEXT PRIMARY KEY,
    session_id       TEXT NOT NULL REFERENCES workspace_sessions(id) ON DELETE CASCADE,
    number           INTEGER NOT NULL,
    kind             TEXT NOT NULL,
    parent_id        TEXT,
    journal_id       TEXT NOT NULL,
    article_type     TEXT NOT NULL,
    summary          TEXT NOT NULL DEFAULT '',
    artifacts        JSONB NOT NULL DEFAULT '{}'::jsonb,
    compiled         BOOLEAN,
    validation_passed BOOLEAN,
    error_count      INTEGER,
    warning_count    INTEGER,
    created_at       TIMESTAMPTZ NOT NULL,
    UNIQUE (session_id, number)
);
"""

_SESSION_FIELDS = ("title", "journal_id", "article_type", "status", "active_run_id", "current_version_id")


class PostgresRepository(WorkspaceRepository):
    def __init__(self, database_url: str, pool_min_size: int = 1, pool_max_size: int = 10) -> None:
        self._dsn = database_url
        self._pool_min_size = pool_min_size
        self._pool_max_size = pool_max_size
        self._pool: Optional[asyncpg.Pool] = None

    async def initialize(self) -> None:
        self._pool = await asyncpg.create_pool(
            self._dsn, min_size=self._pool_min_size, max_size=self._pool_max_size
        )
        async with self._pool.acquire() as conn:
            await conn.execute(_SCHEMA_SQL)

    async def close(self) -> None:
        if self._pool:
            await self._pool.close()

    # ── sessions ──────────────────────────────────────────────

    async def add_session(self, session: Session) -> Session:
        await self._pool.execute(
            """INSERT INTO workspace_sessions
               (id, title, journal_id, article_type, status, active_run_id, current_version_id, created_at, updated_at)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)""",
            session.id, session.title, session.journal_id, session.article_type, session.status.value,
            session.active_run_id, session.current_version_id, session.created_at, session.updated_at,
        )
        return session

    async def get_session(self, session_id: str) -> Optional[Session]:
        row = await self._pool.fetchrow("SELECT * FROM workspace_sessions WHERE id = $1", session_id)
        return Session(**dict(row)) if row else None

    async def list_sessions(self, limit: int) -> list[Session]:
        rows = await self._pool.fetch(
            "SELECT * FROM workspace_sessions ORDER BY updated_at DESC LIMIT $1", limit
        )
        return [Session(**dict(row)) for row in rows]

    async def list_sessions_with_status(self, status: SessionStatus) -> list[Session]:
        rows = await self._pool.fetch("SELECT * FROM workspace_sessions WHERE status = $1", status.value)
        return [Session(**dict(row)) for row in rows]

    async def update_session(self, session_id: str, **changes: Any) -> Session:
        unknown = set(changes) - set(_SESSION_FIELDS)
        if unknown:
            raise ValueError(f"Cannot update session fields: {', '.join(sorted(unknown))}")
        values = {k: (v.value if hasattr(v, "value") else v) for k, v in changes.items()}
        assignments = ", ".join(f"{field} = ${i}" for i, field in enumerate(values, start=3))
        row = await self._pool.fetchrow(
            f"UPDATE workspace_sessions SET updated_at = $2{', ' + assignments if assignments else ''} "
            "WHERE id = $1 RETURNING *",
            session_id, _now(), *values.values(),
        )
        if row is None:
            raise KeyError(session_id)
        return Session(**dict(row))

    async def delete_session(self, session_id: str) -> None:
        await self._pool.execute("DELETE FROM workspace_sessions WHERE id = $1", session_id)

    # ── chat ──────────────────────────────────────────────────

    async def add_message(self, message: ChatMessage) -> ChatMessage:
        await self._pool.execute(
            "INSERT INTO chat_messages (id, session_id, role, content, data, created_at) VALUES ($1, $2, $3, $4, $5::jsonb, $6)",
            message.id, message.session_id, message.role.value, message.content,
            json.dumps(message.data, default=str), message.created_at,
        )
        return message

    async def list_messages(self, session_id: str) -> list[ChatMessage]:
        rows = await self._pool.fetch(
            "SELECT * FROM chat_messages WHERE session_id = $1 ORDER BY created_at", session_id
        )
        return [ChatMessage(**{**dict(row), "data": json.loads(row["data"])}) for row in rows]

    # ── versions ──────────────────────────────────────────────

    async def add_version(self, version: DocumentVersion) -> DocumentVersion:
        await self._pool.execute(
            """INSERT INTO document_versions
               (id, session_id, number, kind, parent_id, journal_id, article_type, summary, artifacts,
                compiled, validation_passed, error_count, warning_count, created_at)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb, $10, $11, $12, $13, $14)""",
            version.id, version.session_id, version.number, version.kind.value, version.parent_id,
            version.journal_id, version.article_type, version.summary,
            json.dumps({k: v.model_dump() for k, v in version.artifacts.items()}),
            version.compiled, version.validation_passed, version.error_count, version.warning_count,
            version.created_at,
        )
        return version

    async def get_version(self, version_id: str) -> Optional[DocumentVersion]:
        row = await self._pool.fetchrow("SELECT * FROM document_versions WHERE id = $1", version_id)
        return self._version(row) if row else None

    async def list_versions(self, session_id: str) -> list[DocumentVersion]:
        rows = await self._pool.fetch(
            "SELECT * FROM document_versions WHERE session_id = $1 ORDER BY number", session_id
        )
        return [self._version(row) for row in rows]

    @staticmethod
    def _version(row: asyncpg.Record) -> DocumentVersion:
        return DocumentVersion(**{**dict(row), "artifacts": json.loads(row["artifacts"])})
