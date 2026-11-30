"""
versions.py — Reading, exporting and editing document versions
=================================================================
    read      a version's files (PDF, .tex, original upload, report, manuscript)
    export    DOCX converted from the version's LaTeX
    edit      recompile hand-edited LaTeX → new EDITED version (validated)

An edited version's content is read back from its LaTeX, so validation
sees the edits and a later agent run builds on them instead of the
previous version's content.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Optional

from app.db.models import DocumentVersion, MessageRole, Session, VersionKind
from app.documents import DocumentProcessor, Manuscript
from app.documents.errors import DocumentError
from app.formatting import CompileResult, DocumentConverter, LatexCompiler
from app.journals import JournalCatalog, JournalRequirements
from app.services.chat import ChatLog
from app.services.errors import ArtifactNotFoundError, NoDocumentError, VersionNotFoundError
from app.services.runs import report_summary
from app.services.sessions import SessionService
from app.validation import FormattingValidator, ValidationReport, ValidationSubject
from app.versions import MEDIA_TYPES, PDF, TEX, VersionFile, VersionStore

logger = logging.getLogger(__name__)

DOCX = "docx"


@dataclass(frozen=True)
class FileContent:
    data: bytes
    media_type: str
    filename: str  # suggested download name


@dataclass(frozen=True)
class RecompileResult:
    version: DocumentVersion
    compile: CompileResult
    report: ValidationReport


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-")[:60] or "paper"


class VersionService:
    def __init__(
        self,
        sessions: SessionService,
        versions: VersionStore,
        journals: JournalCatalog,
        documents: DocumentProcessor,
        compiler: LatexCompiler,
        validator: FormattingValidator,
        converter: DocumentConverter,
        chat: ChatLog,
    ) -> None:
        self._sessions = sessions
        self._versions = versions
        self._documents = documents
        self._journals = journals
        self._compiler = compiler
        self._validator = validator
        self._converter = converter
        self._chat = chat

    # ── read ──────────────────────────────────────────────────

    async def list(self, session_id: str) -> list[DocumentVersion]:
        await self._sessions.get(session_id)
        return await self._versions.list(session_id)

    async def get(self, session_id: str, version_id: str) -> DocumentVersion:
        version = await self._versions.get(version_id)
        if version is None or version.session_id != session_id:
            raise VersionNotFoundError(version_id)
        return version

    async def file(self, session_id: str, version_id: str, name: str) -> FileContent:
        session = await self._sessions.get(session_id)
        version = await self.get(session_id, version_id)
        ref = version.artifacts.get(name)
        if ref is None:
            raise ArtifactNotFoundError(version.number, name)
        filename = PurePosixPath(ref.key).name
        if name != "source":  # the original keeps its own name
            filename = f"{_slug(session.title)}-v{version.number}{PurePosixPath(filename).suffix}"
        return FileContent(await self._versions.read(ref), ref.content_type, filename)

    async def report(self, session_id: str, version_id: str) -> ValidationReport:
        version = await self.get(session_id, version_id)
        report = await self._versions.read_report(version)
        if report is None:
            raise ArtifactNotFoundError(version.number, "report")
        return report

    async def manuscript(self, session_id: str, version_id: str) -> Manuscript:
        return await self._versions.read_manuscript(await self.get(session_id, version_id))

    # ── export ────────────────────────────────────────────────

    async def docx(self, session_id: str, version_id: str) -> FileContent:
        tex = await self.file(session_id, version_id, TEX)
        data = await self._converter.to_docx(tex.data.decode("utf-8"))
        return FileContent(data, MEDIA_TYPES[DOCX], str(PurePosixPath(tex.filename).with_suffix(".docx")))

    # ── edit ──────────────────────────────────────────────────

    async def recompile(self, session_id: str, latex_source: str, base_version_id: Optional[str] = None) -> RecompileResult:
        """Compile the user's edited LaTeX into a new, validated EDITED version."""
        session = await self._sessions.get(session_id)
        base = await self._base(session, base_version_id)
        requirements = self._journals.resolve(base.journal_id, base.article_type)
        manuscript = await self._read_back(latex_source, requirements, base)
        result = await self._compiler.compile(latex_source, requirements.template.engine)
        report = self._validator.validate(ValidationSubject(manuscript, requirements, latex_source, result))

        files = [VersionFile(TEX, "paper.tex", latex_source.encode("utf-8"), MEDIA_TYPES[TEX])]
        if result.pdf:
            files.append(VersionFile(PDF, "paper.pdf", result.pdf, MEDIA_TYPES[PDF]))
        version = await self._versions.create(
            session.id, VersionKind.EDITED, base.journal_id, base.article_type, manuscript, files=tuple(files),
            parent_id=base.id, summary=f"Edited LaTeX — {result.summary}", compiled=result.success, report=report,
        )
        await self._sessions.update(session_id, current_version_id=version.id)
        await self._chat.say(session_id, MessageRole.EVENT, f"Recompiled your edits as version {version.number}: {result.summary}",
                             version_id=version.id, validation=report_summary(report))
        return RecompileResult(version, result, report.model_copy(update={"version_id": version.id}))

    async def _read_back(self, latex_source: str, requirements: JournalRequirements, base: DocumentVersion) -> Manuscript:
        """The edited LaTeX is now the paper: its content, read back from the source."""
        try:
            return (await self._documents.process_latex(latex_source, requirements.structure)).manuscript
        except DocumentError:
            logger.warning("Edited LaTeX could not be read back; keeping version %s's content", base.number, exc_info=True)
            return await self._versions.read_manuscript(base)

    async def _base(self, session: Session, base_version_id: Optional[str]) -> DocumentVersion:
        if base_version_id:
            return await self.get(session.id, base_version_id)
        base = await self._versions.latest(session.id)
        if base is None:
            raise NoDocumentError()
        return base
