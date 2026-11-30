"""
processor.py — Document Processing facade
============================================
The single entry point: file/text in → StructuredDocument out.

In the full Sankalan 2.0 architecture this is the "Document Processing"
stage (extraction + section detection). Chunking/embeddings will plug in
behind this same facade later without touching its callers.
"""

from __future__ import annotations

from app.documents.errors import DocumentTooLargeError
from app.documents.extraction.latex import LatexExtractor
from app.documents.extraction.registry import ExtractorRegistry
from app.documents.models import ExtractedDocument, SourceSummary, StructuredDocument
from app.documents.structuring.assembler import ManuscriptAssembler
from app.documents.structuring.base import SectionDetector
from app.journals.models import StructureRules

PASTED_TEXT_FILENAME = "pasted-text.txt"
LATEX_FILENAME = "paper.tex"


class DocumentProcessor:
    def __init__(
        self,
        extractors: ExtractorRegistry,
        detector: SectionDetector,
        assembler: ManuscriptAssembler,
        max_upload_bytes: int,
    ) -> None:
        self._extractors = extractors
        self._detector = detector
        self._assembler = assembler
        self._max_upload_bytes = max_upload_bytes

    @property
    def supported_extensions(self) -> list[str]:
        return self._extractors.supported_extensions

    def extract(self, filename: str, data: bytes) -> ExtractedDocument:
        if len(data) > self._max_upload_bytes:
            raise DocumentTooLargeError(len(data), self._max_upload_bytes)
        return self._extractors.extract(filename, data)

    async def process_file(
        self, filename: str, data: bytes, structure: StructureRules
    ) -> StructuredDocument:
        return await self.structure(self.extract(filename, data), structure)

    async def process_text(self, text: str, structure: StructureRules) -> StructuredDocument:
        return await self.process_file(PASTED_TEXT_FILENAME, text.encode("utf-8"), structure)

    async def process_latex(self, source: str, structure: StructureRules) -> StructuredDocument:
        """LaTeX the workspace produced (or the user edited) — read whatever upload formats are enabled."""
        return await self.structure(LatexExtractor().extract(LATEX_FILENAME, source.encode("utf-8")), structure)

    async def structure(
        self, document: ExtractedDocument, structure: StructureRules
    ) -> StructuredDocument:
        outline = await self._detector.detect(document, structure)
        manuscript, report = self._assembler.assemble(document, outline)
        return StructuredDocument(
            source=SourceSummary(
                filename=document.filename,
                source_format=document.source_format,
                content_format=document.content_format,
                characters=len(document.text),
                page_count=document.page_count,
            ),
            manuscript=manuscript,
            report=report,
        )
