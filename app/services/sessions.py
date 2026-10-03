"""sessions.py — Workspace sessions: create, find, rename, switch journal, delete."""

from __future__ import annotations

from typing import Any, Optional

from app.db.base import WorkspaceRepository
from app.db.models import ChatMessage, Session, SessionStatus
from app.journals import JournalCatalog
from app.services.chat import ChatLog
from app.services.errors import SessionNotFoundError
from app.versions import VersionStore


class SessionService:
    def __init__(
        self,
        repository: WorkspaceRepository,
        store: VersionStore,
        journals: JournalCatalog,
        chat: ChatLog,
        max_listed: int,
        default_title: str,
    ) -> None:
        self._repo = repository
        self._store = store
        self._journals = journals
        self._chat = chat
        self._max_listed = max_listed
        self.default_title = default_title

    async def create(
        self, title: Optional[str] = None, journal_id: Optional[str] = None, article_type: Optional[str] = None
    ) -> Session:
        requirements = self._journals.resolve(journal_id, article_type)  # validates the choice
        return await self._repo.add_session(Session(
            title=title or self.default_title,
            journal_id=requirements.profile_id,
            article_type=requirements.article_type,
        ))

    async def get(self, session_id: str) -> Session:
        session = await self._repo.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(session_id)
        return session

    async def list(self) -> list[Session]:
        return await self._repo.list_sessions(self._max_listed)

    async def with_status(self, status: SessionStatus) -> list[Session]:
        return await self._repo.list_sessions_with_status(status)

    async def rename(self, session_id: str, title: str) -> Session:
        return await self.update(session_id, title=title)

    async def select_journal(self, session_id: str, journal_id: str, article_type: Optional[str] = None) -> Session:
        requirements = self._journals.resolve(journal_id, article_type)
        return await self.update(session_id, journal_id=requirements.profile_id, article_type=requirements.article_type)

    async def update(self, session_id: str, **changes: Any) -> Session:
        """Field changes made by the workspace services (status, current version, ...)."""
        await self.get(session_id)
        return await self._repo.update_session(session_id, **changes)

    async def delete(self, session_id: str) -> None:
        """Delete the session, its messages, version records AND its stored files."""
        await self.get(session_id)
        await self._store.purge(session_id)
        await self._repo.delete_session(session_id)

    async def messages(self, session_id: str) -> list[ChatMessage]:
        await self.get(session_id)
        return await self._chat.history(session_id)
