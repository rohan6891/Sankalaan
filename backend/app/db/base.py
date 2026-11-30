"""
base.py — Workspace repository interface
===========================================
Sessions, chat messages and document versions. Implementations: memory
(development/tests) and PostgreSQL. Application code depends only on this.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional

from app.db.models import ChatMessage, DocumentVersion, Session, SessionStatus


class WorkspaceRepository(ABC):
    @abstractmethod
    async def initialize(self) -> None:
        """Connect and create the schema if needed (called once at startup)."""

    @abstractmethod
    async def close(self) -> None:
        """Release connections."""

    # ── sessions ──────────────────────────────────────────────

    @abstractmethod
    async def add_session(self, session: Session) -> Session: ...

    @abstractmethod
    async def get_session(self, session_id: str) -> Optional[Session]: ...

    @abstractmethod
    async def list_sessions(self, limit: int) -> list[Session]:
        """Most recently updated first."""

    @abstractmethod
    async def list_sessions_with_status(self, status: SessionStatus) -> list[Session]:
        """Every session in `status` (e.g. runs a restart interrupted)."""

    @abstractmethod
    async def update_session(self, session_id: str, **changes: Any) -> Session:
        """Apply field changes, bump `updated_at`, return the updated session."""

    @abstractmethod
    async def delete_session(self, session_id: str) -> None:
        """Delete a session with its messages and version records."""

    # ── chat ──────────────────────────────────────────────────

    @abstractmethod
    async def add_message(self, message: ChatMessage) -> ChatMessage: ...

    @abstractmethod
    async def list_messages(self, session_id: str) -> list[ChatMessage]:
        """Oldest first."""

    # ── versions ──────────────────────────────────────────────

    @abstractmethod
    async def add_version(self, version: DocumentVersion) -> DocumentVersion: ...

    @abstractmethod
    async def get_version(self, version_id: str) -> Optional[DocumentVersion]: ...

    @abstractmethod
    async def list_versions(self, session_id: str) -> list[DocumentVersion]:
        """Oldest (V1) first."""
