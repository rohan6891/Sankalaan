"""
formatting_pipeline.py — Application service: one formatting run
===================================================================
    resolve journal → structure manuscript → agent analysis
        → render → compile → validate → store artifacts → update session

Emits progress events so any adapter (REST, WebSocket, a future
orchestrator) can consume the same run. Module 6 replaces the linear
steps below with the LangGraph Formatting Agent (conflicts, human
decisions, validate → fix loop) behind this same `run()` interface.
"""

from __future__ import annotations

import logging
from typing import AsyncIterator, Literal, Optional

from pydantic import BaseModel, Field

from app.agent.formatting_agent import FormattingAgentService
from app.db.base import BaseDatabaseRepository
from app.documents import DocumentProcessor, StructuredDocument
from app.formatting import DocumentRenderer, LatexCompiler, LatexDiagnostics
from app.journals import JournalCatalog
from app.schemas.formatting import CompilationResult
from app.storage.base import BaseArtifactStorage
from app.validation import FormattingValidator, ValidationReport, ValidationSubject

logger = logging.getLogger(__name__)


class FormatRequest(BaseModel):
    session_id: str
    raw_text: str
    journal_id: Optional[str] = None
    article_type: Optional[str] = None
    instructions: str = ""


class FormattingOutcome(BaseModel):
    session_id: str
    journal_id: str
    article_type: str
    success: bool
    summary: str
    latex_source: str
    pdf_key: Optional[str]
    tex_key: str
    diagnostics: LatexDiagnostics
    validation: ValidationReport
    warnings: list[str] = Field(default_factory=list)
    structure: StructuredDocument


class PipelineEvent(BaseModel):
    type: Literal["status", "warning", "error", "result"]
    message: str
    outcome: Optional[FormattingOutcome] = None


class SessionNotFoundError(LookupError):
    pass


class ArtifactKeys:
    """Where a session's artifacts live (versioned layout arrives in Module 6)."""

    def __init__(self, session_id: str) -> None:
        self.tex = f"{session_id}/output.tex"
        self.pdf = f"{session_id}/output.pdf"


class FormattingPipeline:
    def __init__(
        self,
        repository: BaseDatabaseRepository,
        storage: BaseArtifactStorage,
        output_bucket: str,
        journals: JournalCatalog,
        documents: DocumentProcessor,
        agent: FormattingAgentService,
        renderer: DocumentRenderer,
        compiler: LatexCompiler,
        validator: FormattingValidator,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._bucket = output_bucket
        self._journals = journals
        self._documents = documents
        self._agent = agent
        self._renderer = renderer
        self._compiler = compiler
        self._validator = validator

    async def run(self, request: FormatRequest) -> AsyncIterator[PipelineEvent]:
        session = await self._repository.get_session(request.session_id)
        if session is None:
            raise SessionNotFoundError(request.session_id)
        journal_id = request.journal_id or session.journal_id
        # a different journal starts from its own default article type
        same_journal = journal_id == session.journal_id
        article_type = request.article_type or (session.article_type if same_journal else None)
        requirements = self._journals.resolve(journal_id, article_type)
        warnings: list[str] = []
        try:
            yield PipelineEvent(type="status", message="Structuring manuscript...")
            structured = await self._documents.process_text(request.raw_text, requirements.structure)
            m = structured.manuscript
            yield PipelineEvent(
                type="status",
                message=f"Found {len(m.sections)} sections, {len(m.references)} references "
                        f"(detector: {structured.report.detector}, coverage {structured.report.coverage:.0%})",
            )
            for warning in structured.report.warnings:
                warnings.append(warning)
                yield PipelineEvent(type="warning", message=warning)

            await self._repository.update_session_state(request.session_id, "planning")
            yield PipelineEvent(type="status", message=f"Checking against {requirements.name} "
                                                       f"({requirements.article_type_label}) requirements...")
            plan = await self._agent.generate_formatting_plan(
                requirements=requirements, raw_text=request.raw_text,
                user_instructions=request.instructions,
            )
            await self._repository.save_formatting_plan(request.session_id, plan)
            for warning in plan.constraint_warnings:
                warnings.append(warning)
                yield PipelineEvent(type="warning", message=warning)

            await self._repository.update_session_state(request.session_id, "compiling")
            rendered = self._renderer.render(m, requirements)
            yield PipelineEvent(type="status", message=f"Compiling with {requirements.template.document_class}...")
            result = await self._compiler.compile(rendered.source, rendered.engine)

            yield PipelineEvent(type="status", message="Validating against the journal's requirements...")
            report = self._validator.validate(ValidationSubject(m, requirements, rendered.source, result))
            yield PipelineEvent(
                type="status",
                message=f"Validation {'passed' if report.passed else 'failed'}: "
                        f"{report.error_count} error(s), {report.warning_count} warning(s)",
            )
            for failure in report.failures:
                yield PipelineEvent(type="warning", message=f"[{failure.check_id}] {failure.message}")

            keys = ArtifactKeys(request.session_id)
            await self._storage.upload_file(self._bucket, keys.tex, rendered.source.encode(), "text/x-tex")
            pdf_key = None
            if result.pdf:
                await self._storage.upload_file(self._bucket, keys.pdf, result.pdf, "application/pdf")
                pdf_key = keys.pdf

            await self._repository.add_compilation_version(
                request.session_id,
                CompilationResult(
                    success=result.success, pdf_key=pdf_key, tex_key=keys.tex,
                    log_output=result.log, error_summary=None if result.success else result.summary,
                    page_count=result.diagnostics.page_count,
                ),
            )
            await self._repository.update_session_state(
                request.session_id,
                state="completed" if result.success else "error",
                current_latex=rendered.source,
                current_pdf_key=pdf_key,
            )
            if not result.success:
                yield PipelineEvent(type="error", message=result.summary)
            # Always end with the outcome: even a failed compile returns its .tex + diagnostics
            yield PipelineEvent(
                type="result",
                message=result.summary,
                outcome=FormattingOutcome(
                    session_id=request.session_id,
                    journal_id=requirements.profile_id,
                    article_type=requirements.article_type,
                    success=result.success,
                    summary=result.summary,
                    latex_source=rendered.source,
                    pdf_key=pdf_key,
                    tex_key=keys.tex,
                    diagnostics=result.diagnostics,
                    validation=report,
                    warnings=warnings,
                    structure=structured,
                ),
            )
        except Exception:
            logger.exception("Formatting run failed for session %s", request.session_id)
            await self._repository.update_session_state(request.session_id, "error")
            raise
