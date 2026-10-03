"""Fixtures: build validation subjects without compiling anything."""

import pytest

from app.config import JournalSettings, ValidationSettings
from app.documents.models import Manuscript, Section
from app.formatting import CompileResult
from app.formatting.compilation.log_parser import parse_latex_log
from app.journals.catalog import JournalCatalog
from app.journals.repository import YamlJournalProfileRepository
from app.validation.pdf_facts import PdfFacts
from app.validation.subject import ValidationContext, ValidationSubject

BODY = "Edge caching cuts latency for video streams [1]. " * 10


@pytest.fixture(scope="session")
def catalog() -> JournalCatalog:
    return JournalCatalog(YamlJournalProfileRepository(JournalSettings().resolved_profiles_dir), "generic")


@pytest.fixture
def manuscript() -> Manuscript:
    return Manuscript(
        content_format="plain",
        title="Edge Caching for Video Streaming",
        authors=["Jane Doe", "John Smith"],
        affiliations=["School of Computing, Example University, India"],
        abstract="We cache video at the network edge. " * 25,  # 175 words
        keywords=["caching", "video", "edge computing", "latency"],
        sections=[
            Section(heading=h, source_heading=h, content=BODY)
            for h in ["Introduction", "Materials and Methods", "Results", "Conclusion"]
        ],
        references=["A. B, Caching, 2020.", "C. D, Video, 2021."],
    )


def pdf_facts(text: str = "", **overrides) -> PdfFacts:
    values = dict(page_count=4, page_width_pt=595.3, page_height_pt=841.9, body_font_size=12.0,
                  narrow_block_ratio=0.0, text=text)
    values.update(overrides)
    return PdfFacts(**values)


def compiled(success: bool = True, log: str = "Output written on paper.pdf (4 pages, 1 bytes).") -> CompileResult:
    return CompileResult(success=success, pdf=b"%PDF" if success else None, log=log, diagnostics=parse_latex_log(log))


@pytest.fixture
def make_ctx(catalog, manuscript):
    """ValidationContext for a journal, with injected PDF facts (no TeX needed)."""

    def _make(journal="generic", article_type=None, overrides=None, latex=None, result=None,
              pdf=None, settings=None, **manuscript_updates) -> ValidationContext:
        requirements = catalog.resolve(journal, article_type, overrides)
        m = manuscript.model_copy(update=manuscript_updates)
        source = latex if latex is not None else (
            f"\\documentclass[{','.join(requirements.template.class_options)}]{{{requirements.template.document_class}}}"
            + ("\n\\linenumbers" if requirements.submission.line_numbers else "")
        )
        text = pdf if isinstance(pdf, str) else None
        facts = pdf if isinstance(pdf, PdfFacts) else pdf_facts(
            text or " ".join([m.title, *m.authors, *m.affiliations, m.abstract, *m.keywords, *m.references,
                              *(s.content for s in m.sections)]),
            body_font_size=float(requirements.layout.font_size_pt),
            narrow_block_ratio=0.9 if requirements.layout.columns == 2 else 0.05,
            page_width_pt=595.3 if requirements.layout.paper == "a4" else 612.0,
            page_height_pt=841.9 if requirements.layout.paper == "a4" else 792.0,
        )
        return ValidationContext(
            subject=ValidationSubject(m, requirements, source, result or compiled()),
            settings=settings or ValidationSettings(),
            pdf_facts=facts,
        )

    return _make
