"""
base.py — Renderer interface
===============================
A renderer is a deterministic TOOL: Manuscript + JournalRequirements →
document source. No LLM, no I/O, same input → same output.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel

from app.documents.models import Manuscript
from app.journals.models import JournalRequirements, TexEngine


class RenderedDocument(BaseModel):
    source: str
    source_format: Literal["latex"]
    template: str
    engine: TexEngine


class DocumentRenderer(ABC):
    @abstractmethod
    def render(self, manuscript: Manuscript, requirements: JournalRequirements) -> RenderedDocument:
        """Lay the manuscript out according to the journal's template rules."""
