"""
memory.py — In-Memory Database Repository
=============================================
Zero-dependency development backend. All data lives in Python
dicts and is lost on restart. Perfect for local development
and testing without spinning up PostgreSQL.
"""

import uuid
from datetime import datetime, timezone
from typing import Optional

from app.db.base import BaseDatabaseRepository
from app.schemas.session import SessionResponse, SessionState
from app.schemas.formatting import FormattingPlan, CompilationResult


class InMemoryRepository(BaseDatabaseRepository):
    """In-memory implementation of the database repository."""

    def __init__(self) -> None:
        self._sessions: dict[str, dict] = {}

    async def initialize(self) -> None:
        """No-op for in-memory storage."""
        pass

    async def close(self) -> None:
        """No-op for in-memory storage."""
        pass

    # ── Session Management ──────────────────────────────────

    async def create_session(
        self,
        journal_id: str,
        article_type: str,
        title: Optional[str] = None,
    ) -> SessionResponse:
        session_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        self._sessions[session_id] = {
            "session_id": session_id,
            "journal_id": journal_id,
            "article_type": article_type,
            "title": title,
            "state": "initialized",
            "current_latex": None,
            "current_pdf_key": None,
            "formatting_plans": [],
            "compilation_history": [],
            "created_at": now,
            "updated_at": now,
        }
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
        data = self._sessions.get(session_id)
        if data is None:
            return None
        return SessionState(**data)

    async def update_session_state(
        self,
        session_id: str,
        state: str,
        current_latex: Optional[str] = None,
        current_pdf_key: Optional[str] = None,
    ) -> None:
        if session_id not in self._sessions:
            raise ValueError(f"Session not found: {session_id}")

        self._sessions[session_id]["state"] = state
        self._sessions[session_id]["updated_at"] = datetime.now(timezone.utc)

        if current_latex is not None:
            self._sessions[session_id]["current_latex"] = current_latex
        if current_pdf_key is not None:
            self._sessions[session_id]["current_pdf_key"] = current_pdf_key

    # ── Formatting Plans ────────────────────────────────────

    async def save_formatting_plan(
        self,
        session_id: str,
        plan: FormattingPlan,
    ) -> None:
        if session_id not in self._sessions:
            raise ValueError(f"Session not found: {session_id}")

        self._sessions[session_id]["formatting_plans"].append(
            plan.model_dump()
        )
        self._sessions[session_id]["updated_at"] = datetime.now(timezone.utc)

    # ── Compilation Versions ────────────────────────────────

    async def add_compilation_version(
        self,
        session_id: str,
        result: CompilationResult,
    ) -> None:
        if session_id not in self._sessions:
            raise ValueError(f"Session not found: {session_id}")

        self._sessions[session_id]["compilation_history"].append(
            result.model_dump()
        )
        self._sessions[session_id]["updated_at"] = datetime.now(timezone.utc)
