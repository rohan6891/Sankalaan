"""
subject.py — What is validated, and the shared context checks read from
==========================================================================
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from functools import cached_property
from typing import Optional

from app.config import ValidationSettings
from app.documents.extraction.latex import plain
from app.documents.models import Manuscript, Section
from app.formatting import CompileResult
from app.journals.models import JournalRequirements
from app.validation.pdf_facts import PdfFacts, inspect_pdf

logger = logging.getLogger(__name__)
_WORD = re.compile(r"[0-9A-Za-zÀ-ÿ]+(?:['’-][0-9A-Za-zÀ-ÿ]+)*")


@dataclass(frozen=True)
class ValidationSubject:
    """One formatted document: its content, its rules, its source and its build."""

    manuscript: Manuscript
    requirements: JournalRequirements
    latex_source: str
    compile_result: CompileResult
    version_id: Optional[str] = None


@dataclass
class ValidationContext:
    """Subject + derived facts, computed lazily and shared across checks."""

    subject: ValidationSubject
    settings: ValidationSettings
    pdf_facts: Optional[PdfFacts] = field(default=None, repr=False)  # injectable (tests)

    @property
    def manuscript(self) -> Manuscript:
        return self.subject.manuscript

    @property
    def requirements(self) -> JournalRequirements:
        return self.subject.requirements

    @property
    def latex(self) -> str:
        return self.subject.latex_source

    @cached_property
    def pdf(self) -> Optional[PdfFacts]:
        if self.pdf_facts is not None:
            return self.pdf_facts
        pdf = self.subject.compile_result.pdf
        if not pdf:
            return None
        try:
            return inspect_pdf(pdf)
        except Exception:  # unreadable PDF: PDF-measured checks simply do not apply
            logger.warning("Compiled PDF could not be inspected", exc_info=True)
            return None

    # ── text helpers (content may be plain text or LaTeX) ─────────

    def plain(self, text: str) -> str:
        return plain(text) if self.manuscript.content_format == "latex" else text

    def words(self, text: str) -> list[str]:
        return _WORD.findall(self.plain(text))

    def find_section(self, names: list[str]) -> Optional[Section]:
        wanted = {n.casefold() for n in names}
        return next((s for s in self.manuscript.sections if s.heading.strip().casefold() in wanted), None)
