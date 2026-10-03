"""
formatting_service.py — The workspace use cases (application service)
=========================================================================
Everything a client (REST, WebSocket, a future orchestrator) can do in a
workspace session, with persistence handled in one place:

    sessions      create / list / switch journal / delete
    documents     upload a paper → V1 (ORIGINAL, immutable)
    runs          run the Formatting Agent → questions → answers → new FORMATTED version
    edits         recompile hand-edited LaTeX → new EDITED version (validated)

The agent graph reasons; this service records sessions, chat messages
and immutable versions around it.
"""

from __future__ import annotations

import logging
import uuid
from typing import AsyncIterator, Optional

from app.agent import AgentEvent, Answers, FormattingAgent, Question
from app.agent.state import FormattingState, manuscript_of, report_of
from app.db.base import WorkspaceRepository
from app.db.models import ChatMessage, DocumentVersion, MessageRole, Session, SessionStatus, VersionKind
from app.documents import DocumentProcessor, StructuredDocument
from app.formatting import CompileResult, LatexCompiler
from app.journals import JournalCatalog
from app.services.errors import NoDocumentError, NotAwaitingInputError, SessionNotFoundError, VersionNotFoundError
from app.services.events import WorkspaceEvent
from app.validation import FormattingValidator, ValidationReport, ValidationSubject
from app.versions import PDF, SOURCE, TEX, VersionFile, VersionStore

logger = logging.getLogger(__name__)

_TEX_TYPE, _PDF_TYPE = "text/x-tex", "application/pdf"
_SOURCE_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".tex": "text/x-tex", ".md": "text/markdown", ".txt": "text/plain",
}


class FormattingService:
    def __init__(
        self,
        repository: WorkspaceRepository,
        versions: VersionStore,
        journals: JournalCatalog,
        documents: DocumentProcessor,
        agent: FormattingAgent,
        compiler: LatexCompiler,
        validator: FormattingValidator,
        max_sessions_listed: int,
        default_title: str,
    ) -> None:
        self._repo = repository
        self._versions = versions
        self._journals = journals
        self._documents = documents
        self._agent = agent
        self._compiler = compiler
        self._validator = validator
        self._max_sessions = max_sessions_listed
        self._default_title = default_title

    # ── sessions ──────────────────────────────────────────────

    async def create_session(
        self, title: Optional[str] = None, journal_id: Optional[str] = None, article_type: Optional[str] = None
    ) -> Session:
        requirements = self._journals.resolve(journal_id, article_type)  # validates the choice
        return await self._repo.add_session(Session(
            title=title or self._default_title,
            journal_id=requirements.profile_id,
            article_type=requirements.article_type,
        ))

    async def get_session(self, session_id: str) -> Session:
        session = await self._repo.get_session(session_id)
        if session is None:
            raise SessionNotFoundError(session_id)
        return session

    async def list_sessions(self) -> list[Session]:
        return await self._repo.list_sessions(self._max_sessions)

    async def rename_session(self, session_id: str, title: str) -> Session:
        await self.get_session(session_id)
        return await self._repo.update_session(session_id, title=title)

    async def select_journal(self, session_id: str, journal_id: str, article_type: Optional[str] = None) -> Session:
        await self.get_session(session_id)
        requirements = self._journals.resolve(journal_id, article_type)
        return await self._repo.update_session(
            session_id, journal_id=requirements.profile_id, article_type=requirements.article_type
        )

    async def delete_session(self, session_id: str) -> None:
        await self.get_session(session_id)
        await self._repo.delete_session(session_id)

    async def messages(self, session_id: str) -> list[ChatMessage]:
        await self.get_session(session_id)
        return await self._repo.list_messages(session_id)

    async def versions(self, session_id: str) -> list[DocumentVersion]:
        await self.get_session(session_id)
        return await self._repo.list_versions(session_id)

    async def get_version(self, session_id: str, version_id: str) -> DocumentVersion:
        version = await self._repo.get_version(version_id)
        if version is None or version.session_id != session_id:
            raise VersionNotFoundError(version_id)
        return version

    # ── documents ─────────────────────────────────────────────

    async def add_document(self, session_id: str, filename: str, data: bytes) -> tuple[DocumentVersion, StructuredDocument]:
        session = await self.get_session(session_id)
        structure = self._journals.resolve(session.journal_id, session.article_type).structure
        structured = await self._documents.process_file(filename, data, structure)
        suffix = filename[filename.rfind("."):].lower() if "." in filename else ""
        source = VersionFile(SOURCE, filename, data, _SOURCE_TYPES.get(suffix, "application/octet-stream"))
        return await self._store_original(session, structured, source), structured

    async def add_text(self, session_id: str, text: str) -> tuple[DocumentVersion, StructuredDocument]:
        session = await self.get_session(session_id)
        structure = self._journals.resolve(session.journal_id, session.article_type).structure
        structured = await self._documents.process_text(text, structure)
        source = VersionFile(SOURCE, structured.source.filename, text.encode("utf-8"), "text/plain")
        return await self._store_original(session, structured, source), structured

    async def _store_original(self, session: Session, structured: StructuredDocument, source: VersionFile) -> DocumentVersion:
        m, report = structured.manuscript, structured.report
        summary = (f"Uploaded {structured.source.filename}: {len(m.sections)} sections, "
                   f"{len(m.references)} references ({report.coverage:.0%} of the text placed).")
        version = await self._versions.create(
            session.id, VersionKind.ORIGINAL, session.journal_id, session.article_type, m,
            files=(source,), summary=summary,
        )
        changes = {"current_version_id": version.id}
        if session.title == self._default_title and m.title:
            changes["title"] = m.title  # name the session after the paper
        await self._repo.update_session(session.id, **changes)
        await self._say(session.id, MessageRole.EVENT, summary,
                        version_id=version.id, warnings=report.warnings)
        return version

    # ── formatting runs ───────────────────────────────────────

    async def run(
        self,
        session_id: str,
        instructions: str = "",
        journal_id: Optional[str] = None,
        article_type: Optional[str] = None,
    ) -> AsyncIterator[WorkspaceEvent]:
        """Start a Formatting Agent run on the latest version of the paper."""
        session = await self.get_session(session_id)
        if journal_id and (journal_id, article_type) != (session.journal_id, session.article_type):
            session = await self.select_journal(session_id, journal_id, article_type)
        base = await self._versions.latest(session_id)
        if base is None:
            raise NoDocumentError()

        run_id = str(uuid.uuid4())
        await self._repo.update_session(session_id, status=SessionStatus.RUNNING, active_run_id=run_id)
        await self._say(session_id, MessageRole.USER, instructions or f"Format my paper for {session.journal_id}.",
                        journal_id=session.journal_id, article_type=session.article_type)
        initial: FormattingState = {
            "session_id": session_id,
            "base_version_id": base.id,
            "journal_id": session.journal_id,
            "article_type": session.article_type,
            "instructions": instructions,
            "manuscript": (await self._versions.read_manuscript(base)).model_dump(mode="json"),
        }
        async for event in self._drive(session_id, run_id, self._agent.start(run_id, initial)):
            yield event

    async def answer(self, session_id: str, answers: Answers) -> AsyncIterator[WorkspaceEvent]:
        """Resume a run that is waiting for the user's answers."""
        session = await self.get_session(session_id)
        if session.status != SessionStatus.AWAITING_INPUT or not session.active_run_id:
            raise NotAwaitingInputError()
        given = sum(1 for value in answers.values() if value)
        await self._say(session_id, MessageRole.USER, f"Answered {given} question(s).", answers=answers)
        await self._repo.update_session(session_id, status=SessionStatus.RUNNING)
        run_id = session.active_run_id
        async for event in self._drive(session_id, run_id, self._agent.resume(run_id, answers)):
            yield event

    async def pending_questions(self, session_id: str) -> list[Question]:
        session = await self.get_session(session_id)
        if session.status != SessionStatus.AWAITING_INPUT or not session.active_run_id:
            return []
        return await self._agent.pending_questions(session.active_run_id)

    async def _drive(self, session_id: str, run_id: str, events: AsyncIterator[AgentEvent]) -> AsyncIterator[WorkspaceEvent]:
        """Forward agent events and persist what happens at the end of each step."""
        try:
            async for event in events:
                if event.type == "questions":
                    await self._repo.update_session(session_id, status=SessionStatus.AWAITING_INPUT)
                    await self._say(session_id, MessageRole.ASSISTANT, event.message, **event.data)
                    yield WorkspaceEvent(type="questions", message=event.message, data=event.data)
                elif event.type == "done":
                    version = await self._store_run_result(session_id, run_id)
                    yield WorkspaceEvent(type="version", message=f"Created version {version.number}.",
                                         data={"version": version.model_dump(mode="json")})
                    yield WorkspaceEvent(type="done", message=event.message, data={"version_id": version.id})
                else:
                    yield WorkspaceEvent(type=event.type, message=event.message, data=event.data)
        except Exception as exc:
            logger.exception("Formatting run %s failed", run_id)
            await self._repo.update_session(session_id, status=SessionStatus.FAILED, active_run_id=None)
            await self._say(session_id, MessageRole.ASSISTANT, f"Something went wrong: {exc}", error=True)
            yield WorkspaceEvent(type="error", message=str(exc))

    async def _store_run_result(self, session_id: str, run_id: str) -> DocumentVersion:
        state = await self._agent.state(run_id)
        report = report_of(state)
        files = [VersionFile(TEX, "paper.tex", state["latex_source"].encode("utf-8"), _TEX_TYPE)]
        if state.get("pdf"):
            files.append(VersionFile(PDF, "paper.pdf", state["pdf"], _PDF_TYPE))
        version = await self._versions.create(
            session_id, VersionKind.FORMATTED, state["journal_id"], state["article_type"], manuscript_of(state),
            files=tuple(files), parent_id=state.get("base_version_id"), summary=state.get("summary", ""),
            compiled=state.get("compiled"), report=report,
        )
        await self._repo.update_session(session_id, status=SessionStatus.COMPLETED, active_run_id=None,
                                        current_version_id=version.id)
        await self._say(session_id, MessageRole.ASSISTANT, state.get("summary", ""), version_id=version.id,
                        validation=self._report_summary(report))
        return version

    # ── hand edits ────────────────────────────────────────────

    async def recompile(
        self, session_id: str, latex_source: str, base_version_id: Optional[str] = None
    ) -> tuple[DocumentVersion, CompileResult, ValidationReport]:
        """Compile the user's edited LaTeX into a new, validated EDITED version."""
        session = await self.get_session(session_id)
        base = await (self.get_version(session_id, base_version_id) if base_version_id else self._versions.latest(session_id))
        if base is None:
            raise NoDocumentError()
        requirements = self._journals.resolve(base.journal_id, base.article_type)
        manuscript = await self._versions.read_manuscript(base)
        result = await self._compiler.compile(latex_source, requirements.template.engine)
        report = self._validator.validate(ValidationSubject(manuscript, requirements, latex_source, result))
        files = [VersionFile(TEX, "paper.tex", latex_source.encode("utf-8"), _TEX_TYPE)]
        if result.pdf:
            files.append(VersionFile(PDF, "paper.pdf", result.pdf, _PDF_TYPE))
        version = await self._versions.create(
            session.id, VersionKind.EDITED, base.journal_id, base.article_type, manuscript, files=tuple(files),
            parent_id=base.id, summary=f"Edited LaTeX — {result.summary}", compiled=result.success, report=report,
        )
        await self._repo.update_session(session_id, current_version_id=version.id)
        await self._say(session_id, MessageRole.EVENT, f"Recompiled your edits as version {version.number}: {result.summary}",
                        version_id=version.id, validation=self._report_summary(report))
        return version, result, report.model_copy(update={"version_id": version.id})

    # ── helpers ───────────────────────────────────────────────

    async def _say(self, session_id: str, role: MessageRole, content: str, **data) -> ChatMessage:
        return await self._repo.add_message(ChatMessage(session_id=session_id, role=role, content=content, data=data))

    @staticmethod
    def _report_summary(report: Optional[ValidationReport]) -> dict:
        if report is None:
            return {}
        return {"passed": report.passed, "errors": report.error_count, "warnings": report.warning_count}
