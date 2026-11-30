"""Extraction: every format yields canonical text + exact block offsets."""

import pytest

from app.documents.errors import ExtractionError, UnsupportedFormatError
from app.documents.models import BlockKind, SourceFormat


def _kinds(document):
    return [(b.kind, b.text, b.level) for b in document.blocks if b.kind != BlockKind.PARAGRAPH]


def test_block_offsets_point_into_text(registry, sample_tex):
    document = registry.extract("paper.tex", sample_tex)
    for block in document.blocks:
        assert document.text[block.start : block.start + len(block.text)] == block.text


def test_plain_text_keeps_paragraph_breaks(registry):
    document = registry.extract("a.txt", b"Line one\nline two\n\n\nNext paragraph\r\n")
    assert document.text == "Line one\nline two\n\nNext paragraph"
    assert document.source_format == SourceFormat.TEXT
    assert document.content_format == "plain"


def test_plain_text_windows_1252_fallback(registry):
    assert registry.extract("a.txt", "café".encode("cp1252")).text == "café"


@pytest.mark.parametrize(
    "markdown, expected",
    [
        (b"# Title\n\n## Intro\ntext\n### Sub\nmore",
         [(BlockKind.TITLE, "Title", None), (BlockKind.HEADING, "Intro", 1), (BlockKind.HEADING, "Sub", 2)]),
        (b"# Intro\ntext\n# Method\nmore",
         [(BlockKind.HEADING, "Intro", 1), (BlockKind.HEADING, "Method", 1)]),
    ],
)
def test_markdown_heading_levels(registry, markdown, expected):
    assert _kinds(registry.extract("a.md", markdown)) == expected


def test_latex_structure_and_body_preserved(registry, sample_tex):
    document = registry.extract("paper.tex", sample_tex)
    assert document.content_format == "latex"
    assert _kinds(document) == [
        (BlockKind.TITLE, "Graph Neural Networks for Traffic Forecasting", None),
        (BlockKind.AUTHOR, "Ada Lovelace", None),
        (BlockKind.AUTHOR, "Alan Turing", None),
        (BlockKind.AFFILIATION, "Dept. of Computing Analytical University", None),
        (BlockKind.AFFILIATION, "Bletchley Institute", None),
        (BlockKind.HEADING, "Abstract", 1),
        (BlockKind.HEADING, "Index Terms", 1),
        (BlockKind.HEADING, "Introduction", 1),
        (BlockKind.HEADING, "Method", 1),
        (BlockKind.HEADING, "Graph Construction", 2),
        (BlockKind.HEADING, "Conclusion", 1),
        (BlockKind.HEADING, "References", 1),
    ]
    assert "Traffic matters~\\cite{smith2020}." in document.text  # LaTeX kept verbatim
    assert "$95\\%$" in document.text
    assert "comment" not in document.text
    assert "\\maketitle" not in document.text
    paragraphs = [b.text for b in document.blocks if b.kind == BlockKind.PARAGRAPH]
    assert r"\bibitem{smith2020} J. Smith, ``Traffic,'' 2020." in paragraphs  # key kept


def test_docx_styles_become_hints(registry, make_docx):
    data = make_docx([
        ("Title", "My Paper"), ("Normal", "Jane Doe"), ("Heading 1", "Introduction"),
        ("Normal", "Body text."), ("Heading 2", "Background"), ("Normal", "More."),
    ])
    document = registry.extract("paper.docx", data)
    assert _kinds(document) == [
        (BlockKind.TITLE, "My Paper", None),
        (BlockKind.HEADING, "Introduction", 1),
        (BlockKind.HEADING, "Background", 2),
    ]
    assert document.source_format == SourceFormat.DOCX


def test_pdf_layout_cues(registry, make_pdf):
    body = ("This is ordinary body text of the paper that runs long enough.", 10, False)
    data = make_pdf([
        [("A Study of PDF Extraction", 20, False), body, ("Introduction", 13, True), body],
        [("Conclusion", 13, True), body],
    ])
    document = registry.extract("paper.pdf", data)
    assert document.page_count == 2
    assert _kinds(document) == [
        (BlockKind.TITLE, "A Study of PDF Extraction", None),
        (BlockKind.HEADING, "Introduction", 1),
        (BlockKind.HEADING, "Conclusion", 1),
    ]


def test_pdf_drops_running_headers_and_page_numbers(registry, make_pdf):
    page = lambda n: [("Journal of Tests", 8, False), (f"Body text on page {n} goes here.", 10, False), (str(n), 8, False)]  # noqa: E731
    document = registry.extract("paper.pdf", make_pdf([page(1), page(2), page(3)]))
    assert "Journal of Tests" not in document.text
    assert all(not b.text.isdigit() for b in document.blocks)


def test_unsupported_and_invalid_files(registry):
    with pytest.raises(UnsupportedFormatError, match=".pdf"):
        registry.extract("paper.odt", b"x")
    with pytest.raises(ExtractionError):
        registry.extract("paper.pdf", b"not a pdf")
    with pytest.raises(ExtractionError):
        registry.extract("paper.docx", b"not a docx")
    with pytest.raises(ExtractionError):
        registry.extract("empty.txt", b"  \n \n")


def test_allowed_extensions_come_from_config():
    from app.documents.extraction.registry import ExtractorRegistry, default_extractors

    registry = ExtractorRegistry(default_extractors(), [".txt"])
    assert registry.supported_extensions == [".txt"]
    with pytest.raises(UnsupportedFormatError):
        registry.extract("a.md", b"# x")
