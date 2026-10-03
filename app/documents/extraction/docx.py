"""docx.py — Word extractor: built-in 'Title' / 'Heading N' styles give exact structure."""

from __future__ import annotations

import io
import re

from app.documents.errors import ExtractionError
from app.documents.extraction.base import DocumentBuilder, DocumentExtractor
from app.documents.models import BlockKind, ExtractedDocument, SourceFormat

_HEADING_STYLE = re.compile(r"^Heading\s+(\d)$", re.IGNORECASE)


class DocxExtractor(DocumentExtractor):
    extensions = (".docx",)

    def extract(self, filename: str, data: bytes) -> ExtractedDocument:
        from docx import Document
        from docx.table import Table

        try:
            document = Document(io.BytesIO(data))
        except Exception as exc:  # python-docx raises several unrelated types
            raise ExtractionError(f"'{filename}' is not a valid .docx file") from exc

        builder = DocumentBuilder()
        for item in document.iter_inner_content():
            if isinstance(item, Table):
                rows = [" | ".join(cell.text.strip() for cell in row.cells) for row in item.rows]
                builder.add("\n".join(rows))
                continue
            style = (item.style.name if item.style is not None else "") or ""
            heading = _HEADING_STYLE.match(style)
            if style.casefold() == "title":
                builder.add(item.text, BlockKind.TITLE)
            elif heading:
                builder.add(item.text, BlockKind.HEADING, level=min(int(heading.group(1)), 4))
            else:
                builder.add(item.text)
        return builder.build(filename, SourceFormat.DOCX)
