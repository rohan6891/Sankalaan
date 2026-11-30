"""
base.py — Extractor interface and shared helpers
===================================================
An extractor turns file bytes into an ExtractedDocument: one canonical
text plus blocks (offsets into that text) carrying structural hints.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from app.documents.errors import ExtractionError
from app.documents.models import (
    BlockKind,
    ContentFormat,
    ExtractedDocument,
    SourceFormat,
    TextBlock,
)

PARAGRAPH_BREAK = "\n\n"
LINE_BREAK = "\n"


class DocumentExtractor(ABC):
    """One implementation per source format."""

    #: lower-case file extensions handled, e.g. (".txt",)
    extensions: tuple[str, ...] = ()

    @abstractmethod
    def extract(self, filename: str, data: bytes) -> ExtractedDocument:
        """Parse raw file bytes."""


class DocumentBuilder:
    """
    Accumulates blocks into one canonical text, recording each block's
    offset — so later stages can slice the text exactly.
    """

    def __init__(self) -> None:
        self._parts: list[str] = []
        self._length = 0
        self._blocks: list[TextBlock] = []

    def add(
        self,
        text: str,
        kind: BlockKind = BlockKind.PARAGRAPH,
        level: Optional[int] = None,
        separator: str = PARAGRAPH_BREAK,
    ) -> None:
        text = text.strip()
        if not text:
            return
        if self._parts:
            self._parts.append(separator)
            self._length += len(separator)
        self._blocks.append(TextBlock(kind=kind, text=text, start=self._length, level=level))
        self._parts.append(text)
        self._length += len(text)

    def has(self, kind: BlockKind) -> bool:
        return any(block.kind == kind for block in self._blocks)

    def build(
        self,
        filename: str,
        source_format: SourceFormat,
        content_format: ContentFormat = "plain",
        page_count: Optional[int] = None,
    ) -> ExtractedDocument:
        if not self._blocks:
            raise ExtractionError(f"No text could be extracted from '{filename}'")
        return ExtractedDocument(
            filename=filename,
            source_format=source_format,
            content_format=content_format,
            text="".join(self._parts),
            blocks=self._blocks,
            page_count=page_count,
        )


def decode_text(data: bytes, filename: str) -> str:
    """Decode text files (UTF-8 with/without BOM, then Windows-1252) and normalise newlines."""
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    raise ExtractionError(f"'{filename}' is not a readable text file")
