"""
models.py — Document Processing Contracts
============================================
Pipeline:  file ──extract──▶ ExtractedDocument ──detect──▶ DocumentOutline
                                     │                          │
                                     └────────── assemble ◀─────┘
                                                    ▼
                                           Manuscript (+ report)

Invariant: the Manuscript is cut out of `ExtractedDocument.text`. Content
is never generated or rewritten — only located, sliced and labelled.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field

ContentFormat = Literal["plain", "latex"]


class SourceFormat(str, Enum):
    TEXT = "text"
    MARKDOWN = "markdown"
    LATEX = "latex"
    DOCX = "docx"
    PDF = "pdf"


# ════════════════════════════════════════════════════════════
# Extraction
# ════════════════════════════════════════════════════════════


class BlockKind(str, Enum):
    """Structural hint attached by an extractor (exact for DOCX/TeX/MD)."""

    TITLE = "title"
    AUTHOR = "author"
    AFFILIATION = "affiliation"
    HEADING = "heading"
    PARAGRAPH = "paragraph"


class TextBlock(BaseModel):
    """A span of `ExtractedDocument.text` with an optional structural hint."""

    kind: BlockKind
    text: str
    start: int = Field(description="Character offset into ExtractedDocument.text")
    level: Optional[int] = Field(default=None, description="Heading level (1 = section)")


class ExtractedDocument(BaseModel):
    filename: str
    source_format: SourceFormat
    content_format: ContentFormat = Field(
        description="'latex' when the body already contains LaTeX markup (from .tex input)"
    )
    text: str
    blocks: list[TextBlock]
    page_count: Optional[int] = None


# ════════════════════════════════════════════════════════════
# Outline (where each part starts)
# ════════════════════════════════════════════════════════════


class PartKind(str, Enum):
    TITLE = "title"
    AUTHORS = "authors"
    AFFILIATIONS = "affiliations"
    ABSTRACT = "abstract"
    KEYWORDS = "keywords"
    SECTION = "section"
    REFERENCES = "references"


class Boundary(BaseModel):
    """Start of one part of the manuscript."""

    kind: PartKind
    anchor: str = Field(description="Verbatim text at which the part starts")
    offset: Optional[int] = Field(
        default=None, description="Exact offset when known (rule-based); else anchor is searched"
    )
    label: str = Field(
        default="", description="Verbatim heading label at the start (stripped from content)"
    )
    display: str = Field(default="", description="Suggested clean heading / title text")
    level: int = 1
    items: list[str] = Field(
        default_factory=list, description="Verbatim items (authors / affiliations / keywords)"
    )


class DocumentOutline(BaseModel):
    detector: str
    boundaries: list[Boundary]

    def count(self, kind: PartKind) -> int:
        return sum(1 for b in self.boundaries if b.kind == kind)


# ════════════════════════════════════════════════════════════
# Manuscript (structured content)
# ════════════════════════════════════════════════════════════


class Section(BaseModel):
    heading: str = Field(description="Display heading, e.g. 'Introduction'")
    source_heading: str = Field(description="Heading exactly as written in the source")
    level: int = 1
    content: str = Field(description="Verbatim body; paragraphs separated by blank lines")


class Manuscript(BaseModel):
    """The paper's content, organised — independent of any journal or layout."""

    content_format: ContentFormat
    title: str = ""
    authors: list[str] = Field(default_factory=list)
    affiliations: list[str] = Field(default_factory=list)
    abstract: str = ""
    keywords: list[str] = Field(default_factory=list)
    sections: list[Section] = Field(default_factory=list)
    references: list[str] = Field(default_factory=list)
    preamble: str = Field(
        default="", description="Leading text not attributed to any part (kept, never dropped)"
    )


class StructuringReport(BaseModel):
    detector: str
    coverage: float = Field(description="Share of source characters placed in the manuscript")
    unmatched_anchors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SourceSummary(BaseModel):
    filename: str
    source_format: SourceFormat
    content_format: ContentFormat
    characters: int
    page_count: Optional[int]


class StructuredDocument(BaseModel):
    """Output of the document processor."""

    source: SourceSummary
    manuscript: Manuscript
    report: StructuringReport
