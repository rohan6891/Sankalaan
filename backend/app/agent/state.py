"""
state.py — The Formatting Agent's graph state
================================================
Complex values are stored as plain JSON-compatible dicts (model_dump) so
any LangGraph checkpointer (memory, PostgreSQL) can persist and restore a
paused run safely; typed accessors convert them back.
"""

from __future__ import annotations

from typing import Any, Optional, TypedDict

from app.agent.questions import Question
from app.documents import Manuscript
from app.formatting import LatexDiagnostics
from app.validation import ValidationReport


class FormattingState(TypedDict, total=False):
    # ── input ─────────────────────────────────────────────────
    session_id: str
    base_version_id: str  # the version this run starts from (lineage of the result)
    journal_id: str
    article_type: str
    instructions: str
    manuscript: dict[str, Any]
    base_formatted: bool  # base version already formatted for this journal: a no-op message changes nothing
    # ── decisions ─────────────────────────────────────────────
    overrides: dict[str, Any]  # journal rules the user chose to override
    pending: list[dict[str, Any]]  # questions to ask now
    answers: dict[str, Optional[str]]
    asked: list[str]  # question ids already asked in this run
    notes: list[str]  # what the agent did / decided (for the summary)
    rounds: int  # fix rounds used
    edit_requests: list[dict[str, Any]]  # content operations to carry out (ContentOperation)
    edits: list[dict[str, Any]]  # what was changed (AppliedEdit): title, part, instruction, before, after, warnings
    unchanged: bool  # nothing to do — no new version
    # ── build ─────────────────────────────────────────────────
    latex_source: str
    engine: str
    pdf: Optional[bytes]
    compiled: bool
    diagnostics: dict[str, Any]
    report: dict[str, Any]
    summary: str


def manuscript_of(state: FormattingState) -> Manuscript:
    return Manuscript.model_validate(state["manuscript"])


def pending_of(state: FormattingState) -> list[Question]:
    return [Question.model_validate(q) for q in state.get("pending", [])]


def report_of(state: FormattingState) -> Optional[ValidationReport]:
    report = state.get("report")
    return ValidationReport.model_validate(report) if report else None


def diagnostics_of(state: FormattingState) -> Optional[LatexDiagnostics]:
    diagnostics = state.get("diagnostics")
    return LatexDiagnostics.model_validate(diagnostics) if diagnostics else None
