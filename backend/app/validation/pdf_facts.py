"""
pdf_facts.py — Measurable facts about a compiled PDF (PyMuPDF)
=================================================================
Measured once per validation and shared by every check.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class PdfFacts:
    page_count: int
    page_width_pt: float
    page_height_pt: float
    body_font_size: float  # char-weighted most common text size
    narrow_block_ratio: float  # share of text blocks narrower than half the page
    measured_blocks: int  # how many substantial text blocks the ratio is based on
    text: str  # normalised: NFKC, de-hyphenated


def normalise_pdf_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)  # 'ﬁ' ligatures → 'fi'
    text = re.sub(r"(?m)^[ \t]*\d{1,4}[ \t]*\n", "", text)  # line numbers / page numbers (lineno)
    return re.sub(r"(\w)-\n(\w)", r"\1\2", text)  # join words hyphenated across lines


def inspect_pdf(pdf: bytes) -> PdfFacts:
    import fitz  # PyMuPDF

    sizes: Counter[float] = Counter()
    widths: list[tuple[float, float]] = []  # (block width, page width)
    texts: list[str] = []
    with fitz.open(stream=pdf, filetype="pdf") as document:
        first = document[0].rect
        for page in document:
            texts.append(page.get_text())
            for block in page.get_text("dict")["blocks"]:
                spans = [s for line in block.get("lines", []) for s in line["spans"] if s["text"].strip()]
                chars = sum(len(s["text"]) for s in spans)
                for span in spans:
                    sizes[round(span["size"] * 2) / 2] += len(span["text"])
                if chars >= 60:  # ignore headings, page numbers, captions
                    x0, _, x1, _ = block["bbox"]
                    widths.append((x1 - x0, page.rect.width))
        page_count = document.page_count

    narrow = sum(1 for width, page_width in widths if width < page_width * 0.5)
    return PdfFacts(
        page_count=page_count,
        page_width_pt=first.width,
        page_height_pt=first.height,
        body_font_size=sizes.most_common(1)[0][0] if sizes else 0.0,
        narrow_block_ratio=narrow / len(widths) if widths else 0.0,
        measured_blocks=len(widths),
        text=normalise_pdf_text("\n".join(texts)),
    )
