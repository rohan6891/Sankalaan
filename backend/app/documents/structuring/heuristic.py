"""
heuristic.py — Rule-based section detection
==============================================
Exact for sources with structural hints (DOCX styles, TeX commands,
Markdown '#', PDF font cues). For plain text it recognises heading-like
lines: numbered ('2.1 Data'), known names/aliases from the journal's
structure rules, ALL-CAPS short lines, and inline labels ('Abstract—').
"""

from __future__ import annotations

import re
from typing import Optional

from app.documents.models import (
    BlockKind,
    Boundary,
    DocumentOutline,
    ExtractedDocument,
    PartKind,
    TextBlock,
)
from app.documents.structuring.base import SectionDetector
from app.documents.structuring.text_utils import normalize, numbering_level, strip_numbering
from app.journals.models import StructureRules

ABSTRACT_LABELS = {"abstract", "summary"}
KEYWORD_LABELS = {"keywords", "key words", "index terms", "keyword"}
REFERENCE_LABELS = {"references", "bibliography", "works cited", "literature cited", "reference"}
_INLINE_LABEL = re.compile(
    r"^(?P<label>abstract|keywords|key words|index terms)\s*[:.—–-]\s*\S", re.IGNORECASE
)
_AFFILIATION_HINT = re.compile(
    r"universit|institut|department|dept\.|school|college|laborator|faculty|centre|center|"
    r"inc\.|ltd|corporation|@",
    re.IGNORECASE,
)
_MAX_HEADING_WORDS = 10
_MAX_TITLE_WORDS = 30


class HeuristicSectionDetector(SectionDetector):
    name = "heuristic"

    async def detect(self, document: ExtractedDocument, structure: StructureRules) -> DocumentOutline:
        known = self._known_headings(structure)
        boundaries: list[Boundary] = []
        front: list[TextBlock] = []  # unlabelled blocks between title and first part

        for block in document.blocks:
            boundary = self._classify(block, known)
            if boundary is None:
                if self._in_front_matter(boundaries):
                    front.append(block)
                continue
            if front:
                boundaries += self._front_matter(front)
                front = []
            self._append(boundaries, boundary)

        if not any(b.kind == PartKind.TITLE for b in boundaries):
            boundaries = self._infer_title(document, boundaries)
        return DocumentOutline(detector=self.name, boundaries=boundaries)

    # ── classification ────────────────────────────────────────

    @staticmethod
    def _known_headings(structure: StructureRules) -> set[str]:
        names = set(structure.required_sections)
        for canonical, aliases in structure.section_aliases.items():
            names.add(canonical)
            names.update(aliases)
        return {normalize(n) for n in names}

    def _classify(self, block: TextBlock, known: set[str]) -> Optional[Boundary]:
        text = block.text
        if block.kind == BlockKind.TITLE:
            return Boundary(kind=PartKind.TITLE, anchor=text, offset=block.start, display=text)
        if block.kind == BlockKind.AUTHOR:
            return Boundary(kind=PartKind.AUTHORS, anchor=text, offset=block.start, items=[text])
        if block.kind == BlockKind.AFFILIATION:
            return Boundary(kind=PartKind.AFFILIATIONS, anchor=text, offset=block.start, items=[text])

        inline = _INLINE_LABEL.match(text)
        if inline:
            label = inline.group("label")
            kind = PartKind.ABSTRACT if normalize(label) in ABSTRACT_LABELS else PartKind.KEYWORDS
            return Boundary(kind=kind, anchor=text[:60], offset=block.start, label=label)

        if block.kind == BlockKind.HEADING or self._looks_like_heading(text, known):
            name = normalize(strip_numbering(text))
            level = block.level or numbering_level(text) or 1
            kind = (
                PartKind.ABSTRACT if name in ABSTRACT_LABELS
                else PartKind.KEYWORDS if name in KEYWORD_LABELS
                else PartKind.REFERENCES if name in REFERENCE_LABELS
                else PartKind.SECTION
            )
            return Boundary(kind=kind, anchor=text, offset=block.start, label=text,
                            display=strip_numbering(text), level=level)
        return None

    @staticmethod
    def _looks_like_heading(text: str, known: set[str]) -> bool:
        if "\n" in text or len(text.split()) > _MAX_HEADING_WORDS or text.rstrip().endswith((".", ",", ";")):
            return False
        name = normalize(strip_numbering(text))
        if name in known or name in ABSTRACT_LABELS | KEYWORD_LABELS | REFERENCE_LABELS:
            return True
        if numbering_level(text) is not None and strip_numbering(text)[:1].isupper():
            return True
        letters = [c for c in text if c.isalpha()]
        return len(letters) >= 4 and all(c.isupper() for c in letters) and len(text.split()) <= 6

    # ── front matter ──────────────────────────────────────────

    @staticmethod
    def _in_front_matter(boundaries: list[Boundary]) -> bool:
        return bool(boundaries) and all(
            b.kind in (PartKind.TITLE, PartKind.AUTHORS, PartKind.AFFILIATIONS) for b in boundaries
        )

    @staticmethod
    def _front_matter(blocks: list[TextBlock]) -> list[Boundary]:
        """Lines between the title and the first part: authors vs affiliations."""
        boundaries: list[Boundary] = []
        for block in blocks:
            kind = PartKind.AFFILIATIONS if _AFFILIATION_HINT.search(block.text) else PartKind.AUTHORS
            boundaries.append(Boundary(kind=kind, anchor=block.text, offset=block.start))
        return boundaries

    @staticmethod
    def _append(boundaries: list[Boundary], boundary: Boundary) -> None:
        """Merge consecutive author/affiliation lines into one part."""
        last = boundaries[-1] if boundaries else None
        if last and last.kind == boundary.kind and boundary.kind in (PartKind.AUTHORS, PartKind.AFFILIATIONS):
            last.items += boundary.items
            return
        boundaries.append(boundary)

    @staticmethod
    def _infer_title(document: ExtractedDocument, boundaries: list[Boundary]) -> list[Boundary]:
        """Plain text: the first block is the title if it is short and precedes every part."""
        first = document.blocks[0]
        first_part = boundaries[0].offset if boundaries else None
        if first.kind != BlockKind.PARAGRAPH or len(first.text.split()) > _MAX_TITLE_WORDS:
            return boundaries
        if first_part is not None and first_part <= first.start:
            return boundaries
        title = Boundary(kind=PartKind.TITLE, anchor=first.text, offset=first.start, display=first.text)
        if first_part is None:
            return [title]  # nothing recognised after it — don't guess authors
        front = [b for b in document.blocks[1:] if b.start < first_part]
        return [title, *HeuristicSectionDetector._front_matter(front), *boundaries]
