"""
pdf.py — PDF extractor (PyMuPDF)
===================================
Text blocks in reading order, with layout cues turned into hints:
* larger-than-body or all-bold short lines → headings (level by size rank)
* largest text on page 1 → title
* page numbers and running headers/footers (repeated on most pages) dropped
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from app.documents.errors import ExtractionError
from app.documents.extraction.base import DocumentBuilder, DocumentExtractor
from app.documents.models import BlockKind, ExtractedDocument, SourceFormat

_BOLD_FLAG = 16
_HEADING_SIZE_RATIO = 1.15
_TITLE_SIZE_RATIO = 1.3
_MAX_HEADING_WORDS = 12


@dataclass
class _RawBlock:
    page: int
    text: str
    max_size: float
    all_bold: bool


def _read_blocks(document) -> list[_RawBlock]:
    blocks: list[_RawBlock] = []
    for page_number, page in enumerate(document):
        for block in page.get_text("dict", sort=True)["blocks"]:
            if block.get("type") != 0:
                continue  # images
            spans = [s for line in block["lines"] for s in line["spans"] if s["text"].strip()]
            if not spans:
                continue
            lines = [" ".join(s["text"] for s in line["spans"]).strip() for line in block["lines"]]
            text = re.sub(r"(\w)-\n(\w)", r"\1\2", "\n".join(l for l in lines if l))  # de-hyphenate
            blocks.append(
                _RawBlock(
                    page=page_number,
                    text=re.sub(r"\s*\n\s*", " ", text).strip(),
                    max_size=max(s["size"] for s in spans),
                    all_bold=all(s["flags"] & _BOLD_FLAG for s in spans),
                )
            )
    return blocks


def _body_size(blocks: list[_RawBlock]) -> float:
    weights: Counter[float] = Counter()
    for block in blocks:
        weights[round(block.max_size, 1)] += len(block.text)
    return weights.most_common(1)[0][0]


def _running_lines(blocks: list[_RawBlock], pages: int) -> set[str]:
    """Texts repeated on at least half of the pages (headers / footers)."""
    if pages < 3:
        return set()
    per_page: dict[int, set[str]] = {}
    for block in blocks:
        if len(block.text) < 120:
            per_page.setdefault(block.page, set()).add(block.text)
    counts = Counter(text for texts in per_page.values() for text in texts)
    return {text for text, n in counts.items() if n >= pages / 2}


class PdfExtractor(DocumentExtractor):
    extensions = (".pdf",)

    def extract(self, filename: str, data: bytes) -> ExtractedDocument:
        import fitz  # PyMuPDF

        try:
            document = fitz.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise ExtractionError(f"'{filename}' is not a valid PDF") from exc
        if document.needs_pass:
            raise ExtractionError(f"'{filename}' is password-protected")

        with document:
            blocks = _read_blocks(document)
            page_count = document.page_count
        if not blocks:
            raise ExtractionError(f"'{filename}' has no extractable text (scanned PDF?)")

        body = _body_size(blocks)
        running = _running_lines(blocks, page_count)
        first_page = [b for b in blocks if b.page == 0]
        title = max(first_page, key=lambda b: b.max_size) if first_page else None
        if title is not None and title.max_size < body * _TITLE_SIZE_RATIO:
            title = None

        def is_heading(block: _RawBlock) -> bool:
            short = len(block.text.split()) <= _MAX_HEADING_WORDS and not block.text.endswith(".")
            return short and (block.max_size >= body * _HEADING_SIZE_RATIO or block.all_bold)

        heading_sizes = sorted(
            {round(b.max_size, 1) for b in blocks if b is not title and is_heading(b)}, reverse=True
        )
        builder = DocumentBuilder()
        for block in blocks:
            if block.text in running or re.fullmatch(r"\d{1,4}", block.text):
                continue
            if block is title:
                builder.add(block.text, BlockKind.TITLE)
            elif is_heading(block):
                level = min(heading_sizes.index(round(block.max_size, 1)) + 1, 3)
                builder.add(block.text, BlockKind.HEADING, level=level)
            else:
                builder.add(block.text)
        return builder.build(filename, SourceFormat.PDF, page_count=page_count)
