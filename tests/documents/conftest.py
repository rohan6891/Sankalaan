"""Fixtures for document processing tests."""

import io
from pathlib import Path

import pytest

from app.config import JournalSettings
from app.documents.extraction.registry import ExtractorRegistry, default_extractors
from app.journals.catalog import JournalCatalog
from app.journals.models import StructureRules
from app.journals.repository import YamlJournalProfileRepository

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
ALL_EXTENSIONS = [".pdf", ".docx", ".tex", ".md", ".txt"]


@pytest.fixture(scope="session")
def structure() -> StructureRules:
    catalog = JournalCatalog(YamlJournalProfileRepository(JournalSettings().resolved_profiles_dir), "generic")
    return catalog.resolve("generic").structure


@pytest.fixture
def registry() -> ExtractorRegistry:
    return ExtractorRegistry(default_extractors(), ALL_EXTENSIONS)


@pytest.fixture
def sample_text() -> bytes:
    return (FIXTURES / "sample_manuscript.txt").read_bytes()


@pytest.fixture
def sample_tex() -> bytes:
    return (FIXTURES / "sample_ieee.tex").read_bytes()


@pytest.fixture
def make_docx():
    """Build a .docx in memory with Word's built-in styles."""

    def _make(paragraphs: list[tuple[str, str]]) -> bytes:
        from docx import Document

        document = Document()
        for style, text in paragraphs:
            document.add_paragraph(text, style=style)
        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue()

    return _make


@pytest.fixture
def make_pdf():
    """Build a PDF in memory: (text, font size, bold) lines, one page each list."""

    def _make(pages: list[list[tuple[str, float, bool]]]) -> bytes:
        import fitz

        document = fitz.open()
        for lines in pages:
            page = document.new_page()
            y = 72
            for text, size, bold in lines:
                page.insert_text((72, y), text, fontsize=size, fontname="hebo" if bold else "helv")
                y += size * 2.2
        return document.tobytes()

    return _make
