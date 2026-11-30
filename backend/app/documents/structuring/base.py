"""base.py — Section detector interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.documents.models import DocumentOutline, ExtractedDocument
from app.journals.models import StructureRules


class SectionDetector(ABC):
    """Finds WHERE each part of the manuscript starts. Never rewrites content."""

    name: str = ""

    @abstractmethod
    async def detect(self, document: ExtractedDocument, structure: StructureRules) -> DocumentOutline:
        """
        Args:
            document: extracted text + structural hints.
            structure: journal structure rules (canonical section names + aliases)
                used to recognise headings.
        """
