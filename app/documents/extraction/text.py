"""text.py — Plain text and Markdown extractors."""

from __future__ import annotations

import re
from typing import Optional

from app.documents.extraction.base import (
    LINE_BREAK,
    PARAGRAPH_BREAK,
    DocumentBuilder,
    DocumentExtractor,
    decode_text,
)
from app.documents.models import BlockKind, ExtractedDocument, SourceFormat

_MD_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")


def _parse_lines(text: str, markdown: bool) -> list[tuple[Optional[int], str]]:
    """(markdown heading depth or None, line) — None marks a blank line as (None, '')."""
    parsed: list[tuple[Optional[int], str]] = []
    for line in text.split("\n"):
        match = _MD_HEADING.match(line) if markdown else None
        parsed.append((len(match.group(1)), match.group(2)) if match else (None, line))
    return parsed


def _build(filename: str, text: str, source_format: SourceFormat, markdown: bool) -> ExtractedDocument:
    lines = _parse_lines(text, markdown)
    depths = [depth for depth, _ in lines if depth is not None]
    # "# Title" followed by "## Section": the single top-level heading is the title
    first_is_title = bool(depths) and depths[0] == 1 and depths.count(1) == 1
    shift = 1 if first_is_title else 0

    builder = DocumentBuilder()
    separator = LINE_BREAK
    for depth, line in lines:
        if depth is None and not line.strip():
            separator = PARAGRAPH_BREAK
        elif depth is None:
            builder.add(line, BlockKind.PARAGRAPH, separator=separator)
            separator = LINE_BREAK
        elif depth == 1 and first_is_title and not builder.has(BlockKind.TITLE):
            builder.add(line, BlockKind.TITLE)
            separator = PARAGRAPH_BREAK
        else:
            builder.add(line, BlockKind.HEADING, level=max(1, depth - shift))
            separator = PARAGRAPH_BREAK
    return builder.build(filename, source_format)


class PlainTextExtractor(DocumentExtractor):
    """Plain text: structure is inferred later by the section detector."""

    extensions = (".txt",)

    def extract(self, filename: str, data: bytes) -> ExtractedDocument:
        return _build(filename, decode_text(data, filename), SourceFormat.TEXT, markdown=False)


class MarkdownExtractor(DocumentExtractor):
    """Markdown: '#'-headings become exact structural hints."""

    extensions = (".md", ".markdown")

    def extract(self, filename: str, data: bytes) -> ExtractedDocument:
        return _build(filename, decode_text(data, filename), SourceFormat.MARKDOWN, markdown=True)
