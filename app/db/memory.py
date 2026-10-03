"""memory.py — In-process repository (development and tests; lost on restart)."""

from __future__ import annotations

from typing import Any, Optional

from app.db.base import WorkspaceRepository
from app.db.models import ChatMessage, DocumentVersion, Session, SessionStatus, _now


class InMemoryRepository(WorkspaceRepository):
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}
        self._messages: dict[str, list[ChatMessage]] = {}
        self._versions: dict[str, DocumentVersion] = {}

    async def initialize(self) -> None:
        pass

    async def close(self) -> None:
        pass

    async def add_session(self, session: Session) -> Session:
        self._sessions[session.id] = session.model_copy()
        return session

    async def get_session(self, session_id: str) -> Optional[Session]:
        session = self._sessions.get(session_id)
        return session.model_copy() if session else None

    async def list_sessions(self, limit: int) -> list[Session]:
        ordered = sorted(self._sessions.values(), key=lambda s: s.updated_at, reverse=True)
        return [s.model_copy() for s in ordered[:limit]]

    async def list_sessions_with_status(self, status: SessionStatus) -> list[Session]:
        return [s.model_copy() for s in self._sessions.values() if s.status == status]

    async def update_session(self, session_id: str, **changes: Any) -> Session:
        if session_id not in self._sessions:
            raise KeyError(session_id)
        updated = self._sessions[session_id].model_copy(update={**changes, "updated_at": _now()})
        self._sessions[session_id] = updated
        return updated.model_copy()

    async def delete_session(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
        self._messages.pop(session_id, None)
        self._versions = {k: v for k, v in self._versions.items() if v.session_id != session_id}

    async def add_message(self, message: ChatMessage) -> ChatMessage:
        self._messages.setdefault(message.session_id, []).append(message)
        return message

    async def list_messages(self, session_id: str) -> list[ChatMessage]:
        return list(self._messages.get(session_id, []))

    async def add_version(self, version: DocumentVersion) -> DocumentVersion:
        self._versions[version.id] = version
        return version

    async def get_version(self, version_id: str) -> Optional[DocumentVersion]:
        return self._versions.get(version_id)

    async def list_versions(self, session_id: str) -> list[DocumentVersion]:
        return sorted((v for v in self._versions.values() if v.session_id == session_id), key=lambda v: v.number)
