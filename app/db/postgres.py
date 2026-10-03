"""
postgres.py — PostgreSQL Database Repository
================================================
Production database backend using asyncpg for fully
asynchronous PostgreSQL access.
"""

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

import asyncpg

from app.db.base import BaseDatabaseRepository
from app.schemas.session import SessionResponse, SessionState
from app.schemas.formatting import FormattingPlan, CompilationResult


_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id   TEXT PRIMARY KEY,
    journal_id   TEXT NOT NULL,
    article_type TEXT NOT NULL,
    title        TEXT,
    state        TEXT NOT NULL DEFAULT 'initialized',
    current_latex TEXT,
    current_pdf_key TEXT,
    formatting_plans JSONB NOT NULL DEFAULT '[]'::jsonb,
    compilation_history JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
-- Upgrade databases created before journal profiles existed (non-destructive)
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS journal_id TEXT;
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS article_type TEXT;
"""


class PostgresRepository(BaseDatabaseRepository):
    """PostgreSQL implementation of the database repository."""

    def __init__(
        self,
        database_url: str,
        pool_min_size: int = 1,
        pool_max_size: int = 10,
    ) -> None:
        self._dsn = database_url
        self._pool_min_size = pool_min_size
        self._pool_max_size = pool_max_size
        self._pool: Optional[asyncpg.Pool] = None

    async def initialize(self) -> None:
        self._pool = await asyncpg.create_pool(
            self._dsn,
            min_size=self._pool_min_size,
            max_size=self._pool_max_size,
        )
        async with self._pool.acquire() as conn:
            await conn.execute(_SCHEMA_SQL)

    async def close(self) -> None:
        if self._pool:
            await self._pool.close()

    # ── Session Management ──────────────────────────────────

    async def create_session(
        self,
        journal_id: str,
        article_type: str,
        title: Optional[str] = None,
    ) -> SessionResponse:
        session_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO sessions
                    (session_id, journal_id, article_type, title, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                session_id,
                journal_id,
                article_type,
                title,
                now,
                now,
            )

        return SessionResponse(
            session_id=session_id,
            journal_id=journal_id,
            article_type=article_type,
            title=title,
            state="initialized",
            created_at=now,
            updated_at=now,
        )

    async def get_session(self, session_id: str) -> Optional[SessionState]:
        async with self._pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT * FROM sessions WHERE session_id = $1", session_id
            )

        if row is None:
            return None

        return SessionState(
            session_id=row["session_id"],
            journal_id=row["journal_id"],
            article_type=row["article_type"],
            title=row["title"],
            state=row["state"],
            current_latex=row["current_latex"],
            current_pdf_key=row["current_pdf_key"],
            formatting_plans=json.loads(row["formatting_plans"]),
            compilation_history=json.loads(row["compilation_history"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    async def update_session_state(
        self,
        session_id: str,
        state: str,
        current_latex: Optional[str] = None,
        current_pdf_key: Optional[str] = None,
    ) -> None:
        now = datetime.now(timezone.utc)
        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE sessions
                SET state = $2, updated_at = $3,
                    current_latex = COALESCE($4, current_latex),
                    current_pdf_key = COALESCE($5, current_pdf_key)
                WHERE session_id = $1
                """,
                session_id,
                state,
                now,
                current_latex,
                current_pdf_key,
            )

    # ── Formatting Plans ────────────────────────────────────

    async def save_formatting_plan(
        self,
        session_id: str,
        plan: FormattingPlan,
    ) -> None:
        now = datetime.now(timezone.utc)
        plan_json = json.dumps(plan.model_dump())

        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE sessions
                SET formatting_plans = formatting_plans || $2::jsonb,
                    updated_at = $3
                WHERE session_id = $1
                """,
                session_id,
                f"[{plan_json}]",
                now,
            )

    # ── Compilation Versions ────────────────────────────────

    async def add_compilation_version(
        self,
        session_id: str,
        result: CompilationResult,
    ) -> None:
        now = datetime.now(timezone.utc)
        result_json = json.dumps(result.model_dump())

        async with self._pool.acquire() as conn:
            await conn.execute(
                """
                UPDATE sessions
                SET compilation_history = compilation_history || $2::jsonb,
                    updated_at = $3
                WHERE session_id = $1
                """,
                session_id,
                f"[{result_json}]",
                now,
            )
