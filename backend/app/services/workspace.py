"""
workspace.py — The workspace use cases, grouped
==================================================
One object that adapters (REST, WebSocket, a future orchestrator) receive;
each member is a focused service:

    sessions   create / list / rename / switch journal / delete / messages
    intake     upload or paste a paper → V1 (immutable original)
    runs       Formatting Agent runs (in the background): start → questions → answers → FORMATTED version
    versions   read / download / DOCX export / recompile edits → EDITED version
"""

from __future__ import annotations

from dataclasses import dataclass

from app.agent import FormattingAgent
from app.db.base import WorkspaceRepository
from app.documents import DocumentProcessor
from app.formatting import DocumentConverter, LatexCompiler
from app.journals import JournalCatalog
from app.services.chat import ChatLog
from app.services.intake import DocumentIntakeService
from app.services.runs import FormattingRunService
from app.services.sessions import SessionService
from app.services.versions import VersionService
from app.validation import FormattingValidator
from app.versions import VersionStore


@dataclass(frozen=True)
class Workspace:
    sessions: SessionService
    intake: DocumentIntakeService
    runs: FormattingRunService
    versions: VersionService

    @classmethod
    def assemble(
        cls,
        repository: WorkspaceRepository,
        store: VersionStore,
        journals: JournalCatalog,
        documents: DocumentProcessor,
        agent: FormattingAgent,
        compiler: LatexCompiler,
        validator: FormattingValidator,
        converter: DocumentConverter,
        max_sessions_listed: int,
        default_session_title: str,
    ) -> "Workspace":
        chat = ChatLog(repository)
        sessions = SessionService(repository, store, journals, chat, max_sessions_listed, default_session_title)
        return cls(
            sessions=sessions,
            intake=DocumentIntakeService(sessions, journals, documents, store, chat),
            runs=FormattingRunService(sessions, store, agent, chat),
            versions=VersionService(sessions, store, journals, documents, compiler, validator, converter, chat),
        )

    async def delete_session(self, session_id: str) -> None:
        """Stop the session's run (if any), then delete the session and its files."""
        await self.sessions.get(session_id)
        await self.runs.cancel(session_id)
        await self.sessions.delete(session_id)

    async def aclose(self) -> None:
        """Shutdown: stop runs in progress (they are marked interrupted)."""
        await self.runs.aclose()
