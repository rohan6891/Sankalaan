"""
repository.py — WorkspaceRepository on PostgreSQL via SQLAlchemy
===================================================================
Metadata only — document files live in object storage (MinIO/local).
The schema is owned by Alembic migrations: `initialize()` connects and
checks the database is at the expected revision, it never creates tables.

Rows (`tables.py`) are converted to and from the Pydantic models that the
rest of the application uses, so nothing outside `app.db` depends on SQLAlchemy.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.db.base import WorkspaceRepository
from app.db.models import ChatMessage, DocumentVersion, Session, SessionStatus, _now
from app.db.sql.engine import create_engine
from app.db.sql.schema import ensure_schema_current
from app.db.sql.tables import ChatMessageRow, DocumentVersionRow, SessionRow

_SESSION_FIELDS = frozenset(
    {"title", "journal_id", "article_type", "status", "active_run_id", "current_version_id"}
)


class SqlRepository(WorkspaceRepository):
    def __init__(
        self,
        database_url: str,
        pool_min_size: int = 1,
        pool_max_size: int = 10,
        verify_schema: bool = True,
    ) -> None:
        self._database_url = database_url
        self._pool_min_size = pool_min_size
        self._pool_max_size = pool_max_size
        self._verify_schema = verify_schema
        self._engine: Optional[AsyncEngine] = None
        self._sessions: Optional[async_sessionmaker[AsyncSession]] = None

    async def initialize(self) -> None:
        self._engine = create_engine(self._database_url, self._pool_min_size, self._pool_max_size)
        self._sessions = async_sessionmaker(self._engine, expire_on_commit=False)
        if self._verify_schema:
            async with self._engine.connect() as conn:
                await ensure_schema_current(conn)

    async def close(self) -> None:
        if self._engine is not None:
            await self._engine.dispose()

    # ── sessions ──────────────────────────────────────────────

    async def add_session(self, session: Session) -> Session:
        async with self._sessions.begin() as db:
            db.add(_session_row(session))
        return session

    async def get_session(self, session_id: str) -> Optional[Session]:
        async with self._sessions() as db:
            row = await db.get(SessionRow, session_id)
            return _session(row) if row else None

    async def list_sessions(self, limit: int) -> list[Session]:
        async with self._sessions() as db:
            rows = await db.scalars(select(SessionRow).order_by(SessionRow.updated_at.desc()).limit(limit))
            return [_session(row) for row in rows]

    async def list_sessions_with_status(self, status: SessionStatus) -> list[Session]:
        async with self._sessions() as db:
            rows = await db.scalars(select(SessionRow).where(SessionRow.status == status.value))
            return [_session(row) for row in rows]

    async def update_session(self, session_id: str, **changes: Any) -> Session:
        unknown = set(changes) - _SESSION_FIELDS
        if unknown:
            raise ValueError(f"Cannot update session fields: {', '.join(sorted(unknown))}")
        async with self._sessions.begin() as db:
            row = await db.get(SessionRow, session_id, with_for_update=True)
            if row is None:
                raise KeyError(session_id)
            for field, value in changes.items():
                setattr(row, field, value.value if hasattr(value, "value") else value)
            row.updated_at = _now()
        return _session(row)

    async def delete_session(self, session_id: str) -> None:
        # messages and versions go with it (ON DELETE CASCADE)
        async with self._sessions.begin() as db:
            await db.execute(delete(SessionRow).where(SessionRow.id == session_id))

    # ── chat ──────────────────────────────────────────────────

    async def add_message(self, message: ChatMessage) -> ChatMessage:
        async with self._sessions.begin() as db:
            db.add(ChatMessageRow(
                id=message.id, session_id=message.session_id, role=message.role.value,
                content=message.content, data=message.data, created_at=message.created_at,
            ))
        return message

    async def list_messages(self, session_id: str) -> list[ChatMessage]:
        async with self._sessions() as db:
            rows = await db.scalars(
                select(ChatMessageRow).where(ChatMessageRow.session_id == session_id)
                .order_by(ChatMessageRow.created_at)
            )
            return [
                ChatMessage(id=r.id, session_id=r.session_id, role=r.role, content=r.content,
                            data=r.data, created_at=r.created_at)
                for r in rows
            ]

    # ── versions ──────────────────────────────────────────────

    async def add_version(self, version: DocumentVersion) -> DocumentVersion:
        async with self._sessions.begin() as db:
            db.add(DocumentVersionRow(
                id=version.id, session_id=version.session_id, number=version.number,
                kind=version.kind.value, parent_id=version.parent_id, journal_id=version.journal_id,
                article_type=version.article_type, summary=version.summary,
                artifacts={name: ref.model_dump() for name, ref in version.artifacts.items()},
                compiled=version.compiled, validation_passed=version.validation_passed,
                error_count=version.error_count, warning_count=version.warning_count,
                created_at=version.created_at,
            ))
        return version

    async def get_version(self, version_id: str) -> Optional[DocumentVersion]:
        async with self._sessions() as db:
            row = await db.get(DocumentVersionRow, version_id)
            return _version(row) if row else None

    async def list_versions(self, session_id: str) -> list[DocumentVersion]:
        async with self._sessions() as db:
            rows = await db.scalars(
                select(DocumentVersionRow).where(DocumentVersionRow.session_id == session_id)
                .order_by(DocumentVersionRow.number)
            )
            return [_version(row) for row in rows]


# ── row ⇄ model mapping ───────────────────────────────────────


def _session_row(session: Session) -> SessionRow:
    return SessionRow(
        id=session.id, title=session.title, journal_id=session.journal_id,
        article_type=session.article_type, status=session.status.value,
        active_run_id=session.active_run_id, current_version_id=session.current_version_id,
        created_at=session.created_at, updated_at=session.updated_at,
    )


def _session(row: SessionRow) -> Session:
    return Session(
        id=row.id, title=row.title, journal_id=row.journal_id, article_type=row.article_type,
        status=row.status, active_run_id=row.active_run_id, current_version_id=row.current_version_id,
        created_at=row.created_at, updated_at=row.updated_at,
    )


def _version(row: DocumentVersionRow) -> DocumentVersion:
    return DocumentVersion(
        id=row.id, session_id=row.session_id, number=row.number, kind=row.kind, parent_id=row.parent_id,
        journal_id=row.journal_id, article_type=row.article_type, summary=row.summary,
        artifacts=row.artifacts, compiled=row.compiled, validation_passed=row.validation_passed,
        error_count=row.error_count, warning_count=row.warning_count, created_at=row.created_at,
    )
