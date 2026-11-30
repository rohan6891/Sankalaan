"""
assembler.py — Slice the source text into a Manuscript
=========================================================
Deterministic. Given an outline (where parts start), each part's content
is the verbatim text up to the next part. Anything an outline suggests
(items, clean headings) is accepted only if it matches the source text;
otherwise the text itself is used. Nothing is dropped: leading text that
belongs to no part is kept in `Manuscript.preamble`.
"""

from __future__ import annotations

from typing import Callable, Optional

from app.documents.models import (
    Boundary,
    DocumentOutline,
    ExtractedDocument,
    Manuscript,
    PartKind,
    Section,
    StructuringReport,
)
from app.documents.structuring.splitting import (
    split_affiliations,
    split_keywords,
    split_people,
    split_references,
)
from app.documents.structuring.text_utils import (
    alnum_length,
    find_anchor,
    label_start_before,
    normalize,
    same_words,
    smart_title,
    strip_label,
    strip_numbering,
)

_MIN_ITEM_COVERAGE = 0.8  # verified items must account for most of their region
_MAX_TITLE_WORDS = 40

_Handler = Callable[[Manuscript, Boundary, str, list[str]], None]


class ManuscriptAssembler:
    def assemble(
        self, document: ExtractedDocument, outline: DocumentOutline
    ) -> tuple[Manuscript, StructuringReport]:
        text = document.text
        located, unmatched = self._locate(text, outline.boundaries)
        manuscript = Manuscript(content_format=document.content_format)
        warnings: list[str] = []

        if not located:
            manuscript.preamble = text.strip()
            warnings.append("No structure detected — the whole text is kept as unassigned preamble.")
        else:
            manuscript.preamble = text[: located[0][0]].strip()
            ends = [position for position, _ in located[1:]] + [len(text)]
            for (start, boundary), end in zip(located, ends):
                self._handlers[boundary.kind](self, manuscript, boundary, text[start:end], warnings)

        warnings += self._missing_parts(manuscript)
        if unmatched:
            warnings.append(f"{len(unmatched)} detected part(s) could not be located in the text.")
        total = alnum_length(text) or 1
        report = StructuringReport(
            detector=outline.detector,
            coverage=round(1 - alnum_length(manuscript.preamble) / total, 4),
            unmatched_anchors=unmatched,
            warnings=warnings,
        )
        return manuscript, report

    # ── locating ──────────────────────────────────────────────

    @staticmethod
    def _locate(text: str, boundaries: list[Boundary]) -> tuple[list[tuple[int, Boundary]], list[str]]:
        """Resolve each boundary to an offset; parts must appear in increasing order."""
        located: list[tuple[int, Boundary]] = []
        unmatched: list[str] = []
        cursor = 0
        for boundary in boundaries:
            position = (
                boundary.offset
                if boundary.offset is not None
                else find_anchor(text, boundary.anchor, cursor)
            )
            if position is not None and boundary.label:
                # an anchor copied without its heading ('the fourth…' instead of
                # '1 introduction the fourth…'): start the part at the label
                position = label_start_before(text, position, boundary.label, floor=cursor) or position
            if position is None or position < cursor:
                unmatched.append(boundary.anchor)
                continue
            located.append((position, boundary))
            cursor = position + 1
        return located, unmatched

    # ── per-part handlers ─────────────────────────────────────

    @staticmethod
    def _verified_items(items: list[str], content: str) -> Optional[list[str]]:
        """Suggested items, only if each occurs in the text and together they cover it."""
        region = normalize(content)
        verified = [item.strip() for item in items if normalize(item) and normalize(item) in region]
        if not verified or alnum_length("".join(verified)) < _MIN_ITEM_COVERAGE * alnum_length(content):
            return None
        return verified

    def _title(self, m: Manuscript, b: Boundary, region: str, warnings: list[str]) -> None:
        content = " ".join(strip_label(region, b.label).split())
        m.title = smart_title(b.display if same_words(b.display, content) else content)
        if len(content.split()) > _MAX_TITLE_WORDS:
            warnings.append("The title looks unusually long — front matter may not be separated.")

    def _authors(self, m: Manuscript, b: Boundary, region: str, _: list[str]) -> None:
        content = strip_label(region, b.label)
        items = self._verified_items(b.items, content) or split_people(content)
        m.authors += [smart_title(item) for item in items]

    def _affiliations(self, m: Manuscript, b: Boundary, region: str, _: list[str]) -> None:
        content = strip_label(region, b.label)
        items = self._verified_items(b.items, content) or split_affiliations(content)
        m.affiliations += [smart_title(item) for item in items]

    def _abstract(self, m: Manuscript, b: Boundary, region: str, _: list[str]) -> None:
        content = strip_label(region, b.label)
        m.abstract = f"{m.abstract}\n\n{content}".strip() if m.abstract else content

    def _keywords(self, m: Manuscript, b: Boundary, region: str, _: list[str]) -> None:
        content = strip_label(region, b.label)
        m.keywords += self._verified_items(b.items, content) or split_keywords(content)

    def _section(self, m: Manuscript, b: Boundary, region: str, warnings: list[str]) -> None:
        source_heading = " ".join(b.label.split())
        base = strip_numbering(source_heading)
        if b.display and same_words(b.display, base):
            heading = smart_title(b.display)
        elif base:
            heading = smart_title(base)
        else:
            heading = b.display.strip() or "Untitled section"
            warnings.append(f"A section starting with '{b.anchor[:40]}' has no heading label.")
        m.sections.append(
            Section(
                heading=heading,
                source_heading=source_heading,
                level=b.level,
                content=strip_label(region, b.label),
            )
        )

    def _references(self, m: Manuscript, b: Boundary, region: str, _: list[str]) -> None:
        m.references += split_references(strip_label(region, b.label))

    # One handler per part kind — a new PartKind only needs a new handler here.
    _handlers: dict[PartKind, _Handler] = {
        PartKind.TITLE: _title,
        PartKind.AUTHORS: _authors,
        PartKind.AFFILIATIONS: _affiliations,
        PartKind.ABSTRACT: _abstract,
        PartKind.KEYWORDS: _keywords,
        PartKind.SECTION: _section,
        PartKind.REFERENCES: _references,
    }

    # ── report ────────────────────────────────────────────────

    @staticmethod
    def _missing_parts(m: Manuscript) -> list[str]:
        checks = [
            (m.title, "No title detected."),
            (m.abstract, "No abstract detected."),
            (m.sections, "No body sections detected."),
            (m.references, "No reference list detected."),
        ]
        return [message for present, message in checks if not present]
