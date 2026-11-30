"""
auto.py — Rule-based first, LLM when the text has too little structure
=========================================================================
Cheap, deterministic detection is preferred; the LLM is used only when
rules find fewer than `min_sections` body sections. If the LLM fails the
rule-based outline is still returned (degraded, never broken).
"""

from __future__ import annotations

import logging
from typing import Optional

from app.documents.models import DocumentOutline, ExtractedDocument, PartKind
from app.documents.structuring.base import SectionDetector
from app.journals.models import StructureRules

logger = logging.getLogger(__name__)


class AutoSectionDetector(SectionDetector):
    name = "auto"

    def __init__(
        self,
        rule_based: SectionDetector,
        llm_based: Optional[SectionDetector],
        min_sections: int,
    ) -> None:
        self._rule_based = rule_based
        self._llm_based = llm_based
        self._min_sections = min_sections

    async def detect(self, document: ExtractedDocument, structure: StructureRules) -> DocumentOutline:
        outline = await self._rule_based.detect(document, structure)
        if outline.count(PartKind.SECTION) >= self._min_sections or self._llm_based is None:
            return outline
        try:
            return await self._llm_based.detect(document, structure)
        except Exception:
            logger.exception("LLM section detection failed; using rule-based outline")
            return outline.model_copy(update={"detector": f"{outline.detector} (llm failed)"})
