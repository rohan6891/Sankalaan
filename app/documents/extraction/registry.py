"""
registry.py — Picks the extractor for a file
===============================================
To support a new format: implement DocumentExtractor and add it to
`default_extractors()` — nothing else changes.
"""

from __future__ import annotations

from pathlib import PurePath

from app.documents.errors import UnsupportedFormatError
from app.documents.extraction.base import DocumentExtractor
from app.documents.extraction.docx import DocxExtractor
from app.documents.extraction.latex import LatexExtractor
from app.documents.extraction.pdf import PdfExtractor
from app.documents.extraction.text import MarkdownExtractor, PlainTextExtractor
from app.documents.models import ExtractedDocument


def default_extractors() -> list[DocumentExtractor]:
    return [PlainTextExtractor(), MarkdownExtractor(), LatexExtractor(), DocxExtractor(), PdfExtractor()]


class ExtractorRegistry:
    def __init__(self, extractors: list[DocumentExtractor], allowed_extensions: list[str]) -> None:
        allowed = {ext.lower() for ext in allowed_extensions}
        self._by_extension = {
            ext: extractor
            for extractor in extractors
            for ext in extractor.extensions
            if ext in allowed
        }

    @property
    def supported_extensions(self) -> list[str]:
        return sorted(self._by_extension)

    def extract(self, filename: str, data: bytes) -> ExtractedDocument:
        extension = PurePath(filename).suffix.lower()
        extractor = self._by_extension.get(extension)
        if extractor is None:
            raise UnsupportedFormatError(filename, self.supported_extensions)
        return extractor.extract(filename, data)
