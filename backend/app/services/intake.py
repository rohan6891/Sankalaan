"""intake.py — Bringing a paper into a session: upload/paste → structured V1 (immutable original)."""

from __future__ import annotations

from pathlib import PurePath

from app.db.models import DocumentVersion, MessageRole, Session, VersionKind
from app.documents import DocumentProcessor, StructuredDocument
from app.journals import JournalCatalog
from app.services.chat import ChatLog
from app.services.sessions import SessionService
from app.versions import SOURCE, VersionFile, VersionStore

_SOURCE_MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".tex": "text/x-tex",
    ".md": "text/markdown",
    ".txt": "text/plain",
}


class DocumentIntakeService:
    def __init__(
        self,
        sessions: SessionService,
        journals: JournalCatalog,
        documents: DocumentProcessor,
        versions: VersionStore,
        chat: ChatLog,
    ) -> None:
        self._sessions = sessions
        self._journals = journals
        self._documents = documents
        self._versions = versions
        self._chat = chat

    async def add_file(self, session_id: str, filename: str, data: bytes) -> tuple[DocumentVersion, StructuredDocument]:
        session = await self._sessions.get(session_id)
        structured = await self._documents.process_file(filename, data, self._structure(session))
        media_type = _SOURCE_MEDIA_TYPES.get(PurePath(filename).suffix.lower(), "application/octet-stream")
        return await self._store(session, structured, VersionFile(SOURCE, filename, data, media_type)), structured

    async def add_text(self, session_id: str, text: str) -> tuple[DocumentVersion, StructuredDocument]:
        session = await self._sessions.get(session_id)
        structured = await self._documents.process_text(text, self._structure(session))
        source = VersionFile(SOURCE, structured.source.filename, text.encode("utf-8"), "text/plain")
        return await self._store(session, structured, source), structured

    def _structure(self, session: Session):
        # the journal's section names and aliases help recognise headings
        return self._journals.resolve(session.journal_id, session.article_type).structure

    async def _store(self, session: Session, structured: StructuredDocument, source: VersionFile) -> DocumentVersion:
        m, report = structured.manuscript, structured.report
        summary = (f"Uploaded {structured.source.filename}: {len(m.sections)} sections, "
                   f"{len(m.references)} references ({report.coverage:.0%} of the text placed).")
        version = await self._versions.create(
            session.id, VersionKind.ORIGINAL, session.journal_id, session.article_type, m,
            files=(source,), summary=summary,
        )
        changes = {"current_version_id": version.id}
        if session.title == self._sessions.default_title and m.title:
            changes["title"] = m.title  # name the session after the paper
        await self._sessions.update(session.id, **changes)
        await self._chat.say(session.id, MessageRole.EVENT, summary, version_id=version.id, warnings=report.warnings)
        return version
