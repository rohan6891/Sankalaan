"""
runs.py — Formatting Agent runs in a session
===============================================
start → (questions → answers)* → done. The agent graph reasons; this
service records the conversation, session status and the resulting
immutable FORMATTED version.
"""

from __future__ import annotations

import logging
import uuid
from typing import AsyncIterator, Optional

from app.agent import AgentEvent, Answers, FormattingAgent, Question
from app.agent.state import FormattingState, manuscript_of, report_of
from app.db.models import DocumentVersion, MessageRole, SessionStatus, VersionKind
from app.services.chat import ChatLog
from app.services.errors import NoDocumentError, NotAwaitingInputError
from app.services.events import WorkspaceEvent
from app.services.sessions import SessionService
from app.validation import ValidationReport
from app.versions import MEDIA_TYPES, PDF, TEX, VersionFile, VersionStore

logger = logging.getLogger(__name__)


def report_summary(report: Optional[ValidationReport]) -> dict:
    if report is None:
        return {}
    return {"passed": report.passed, "errors": report.error_count, "warnings": report.warning_count}


class FormattingRunService:
    def __init__(self, sessions: SessionService, versions: VersionStore, agent: FormattingAgent, chat: ChatLog) -> None:
        self._sessions = sessions
        self._versions = versions
        self._agent = agent
        self._chat = chat

    async def start(
        self,
        session_id: str,
        instructions: str = "",
        journal_id: Optional[str] = None,
        article_type: Optional[str] = None,
    ) -> AsyncIterator[WorkspaceEvent]:
        """Run the Formatting Agent on the latest version of the paper."""
        session = await self._sessions.get(session_id)
        if journal_id and (journal_id, article_type) != (session.journal_id, session.article_type):
            session = await self._sessions.select_journal(session_id, journal_id, article_type)
        base = await self._versions.latest(session_id)
        if base is None:
            raise NoDocumentError()

        run_id = str(uuid.uuid4())
        await self._sessions.update(session_id, status=SessionStatus.RUNNING, active_run_id=run_id)
        await self._chat.say(session_id, MessageRole.USER, instructions or f"Format my paper for {session.journal_id}.",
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
        """Resume the run that is waiting for the user's answers."""
        session = await self._sessions.get(session_id)
        if session.status != SessionStatus.AWAITING_INPUT or not session.active_run_id:
            raise NotAwaitingInputError()
        given = sum(1 for value in answers.values() if value)
        await self._chat.say(session_id, MessageRole.USER, f"Answered {given} question(s).", answers=answers)
        await self._sessions.update(session_id, status=SessionStatus.RUNNING)
        run_id = session.active_run_id
        async for event in self._drive(session_id, run_id, self._agent.resume(run_id, answers)):
            yield event

    async def pending_questions(self, session_id: str) -> list[Question]:
        session = await self._sessions.get(session_id)
        if session.status != SessionStatus.AWAITING_INPUT or not session.active_run_id:
            return []
        return await self._agent.pending_questions(session.active_run_id)

    async def _drive(self, session_id: str, run_id: str, events: AsyncIterator[AgentEvent]) -> AsyncIterator[WorkspaceEvent]:
        """Forward agent events; persist what happens at the end of each step."""
        try:
            async for event in events:
                if event.type == "questions":
                    await self._sessions.update(session_id, status=SessionStatus.AWAITING_INPUT)
                    await self._chat.say(session_id, MessageRole.ASSISTANT, event.message, **event.data)
                    yield WorkspaceEvent(type="questions", message=event.message, data=event.data)
                elif event.type == "done":
                    version = await self._store_result(session_id, run_id)
                    yield WorkspaceEvent(type="version", message=f"Created version {version.number}.",
                                         data={"version": version.model_dump(mode="json")})
                    yield WorkspaceEvent(type="done", message=event.message, data={"version_id": version.id})
                else:
                    yield WorkspaceEvent(type=event.type, message=event.message, data=event.data)
        except Exception as exc:
            logger.exception("Formatting run %s failed", run_id)
            await self._sessions.update(session_id, status=SessionStatus.FAILED, active_run_id=None)
            await self._chat.say(session_id, MessageRole.ASSISTANT, f"Something went wrong: {exc}", error=True)
            yield WorkspaceEvent(type="error", message=str(exc))

    async def _store_result(self, session_id: str, run_id: str) -> DocumentVersion:
        state = await self._agent.state(run_id)
        report = report_of(state)
        files = [VersionFile(TEX, "paper.tex", state["latex_source"].encode("utf-8"), MEDIA_TYPES[TEX])]
        if state.get("pdf"):
            files.append(VersionFile(PDF, "paper.pdf", state["pdf"], MEDIA_TYPES[PDF]))
        version = await self._versions.create(
            session_id, VersionKind.FORMATTED, state["journal_id"], state["article_type"], manuscript_of(state),
            files=tuple(files), parent_id=state.get("base_version_id"), summary=state.get("summary", ""),
            compiled=state.get("compiled"), report=report,
        )
        await self._sessions.update(session_id, status=SessionStatus.COMPLETED, active_run_id=None,
                                    current_version_id=version.id)
        await self._chat.say(session_id, MessageRole.ASSISTANT, state.get("summary", ""),
                             version_id=version.id, validation=report_summary(report))
        return version
