"""Detection + assembly: structure is found, content is never lost or rewritten."""

import re
from collections import Counter

from app.documents.models import Boundary, DocumentOutline, PartKind
from app.documents.processor import DocumentProcessor
from app.documents.structuring.assembler import ManuscriptAssembler
from app.documents.structuring.auto import AutoSectionDetector
from app.documents.structuring.heuristic import HeuristicSectionDetector
from app.documents.structuring.llm import LLMOutline, LLMSectionDetector, OutlineEntry
from tests.stubs import StubLLMProvider


def _words(text: str) -> Counter:
    return Counter(re.findall(r"[0-9a-z]+", text.casefold()))


def _manuscript_words(m) -> Counter:
    parts = [m.preamble, m.title, m.abstract, *m.authors, *m.affiliations, *m.keywords, *m.references]
    for section in m.sections:
        parts += [section.source_heading, section.content]
    return _words(" ".join(parts))


def _processor(registry, detector) -> DocumentProcessor:
    return DocumentProcessor(registry, detector, ManuscriptAssembler(), max_upload_bytes=10**7)


# The outline an LLM would return for tests/fixtures/sample_manuscript.txt
SAMPLE_OUTLINE = LLMOutline(entries=[
    OutlineEntry(kind="title", start_text="deep learning for predictive maintenance",
                 clean_heading="Deep Learning for Predictive Maintenance in Industrial Manufacturing: A Comparative Study"),
    OutlineEntry(kind="authors", start_text="john doe jane smith", items=["john doe", "jane smith"]),
    OutlineEntry(kind="affiliations", start_text="department of computer science",
                 items=["department of computer science", "university of technology"]),
    OutlineEntry(kind="abstract", start_text="abstract predictive maintenance is crucial", label="abstract"),
    OutlineEntry(kind="section", start_text="1 introduction the fourth industrial", label="1 introduction",
                 clean_heading="Introduction"),
    OutlineEntry(kind="section", start_text="2 methodology our approach", label="2 methodology",
                 clean_heading="Research Design"),  # rename attempt — must be rejected
    OutlineEntry(kind="section", start_text="3 results the models were", label="3 results", clean_heading="Results"),
    OutlineEntry(kind="section", start_text="4 conclusion in this paper", label="4 conclusion",
                 clean_heading="Conclusion"),
    OutlineEntry(kind="references", start_text="references 1 lee j et al", label="references"),
])


async def test_llm_outline_on_unstructured_sample(registry, structure, sample_text):
    result = await _processor(registry, LLMSectionDetector(StubLLMProvider(SAMPLE_OUTLINE), 60_000)) \
        .process_file("sample.txt", sample_text, structure)
    m = result.manuscript

    assert m.title.startswith("Deep Learning for Predictive Maintenance")
    assert m.authors == ["John Doe", "Jane Smith"]
    assert m.affiliations == ["Department of Computer Science", "University of Technology"]
    assert m.abstract.startswith("predictive maintenance is crucial")
    assert [s.heading for s in m.sections] == ["Introduction", "Methodology", "Results", "Conclusion"]
    assert len(m.references) == 2
    assert result.report.coverage == 1.0 and result.report.detector == "llm"

    # content preservation: only heading labels and list numbering may be missing
    missing = _words(sample_text.decode()) - _manuscript_words(m)
    assert set(missing) <= {"abstract", "references", "1", "2"}


async def test_anchor_without_its_heading_label_is_moved_back(registry, structure):
    """LLMs sometimes copy the words AFTER the heading; the label must not leak into the previous part."""
    text = b"Title here abstract we study x 1 introduction the fourth revolution 2 results it works references 1 a b 2020"
    outline = LLMOutline(entries=[
        OutlineEntry(kind="title", start_text="Title here"),
        OutlineEntry(kind="abstract", start_text="we study x", label="abstract"),
        OutlineEntry(kind="section", start_text="the fourth revolution", label="1 introduction", clean_heading="Introduction"),
        OutlineEntry(kind="section", start_text="it works", label="2 results", clean_heading="Results"),
        OutlineEntry(kind="references", start_text="1 a b 2020", label="references"),
    ])
    m = (await _processor(registry, LLMSectionDetector(StubLLMProvider(outline), 1000))
         .process_file("a.txt", text, structure)).manuscript
    assert m.abstract == "we study x"
    assert [(s.heading, s.content) for s in m.sections] == [("Introduction", "the fourth revolution"), ("Results", "it works")]
    assert m.title == "Title here"  # mixed case is the author's choice — kept


async def test_unverifiable_items_fall_back_to_source_text(registry, structure):
    text = b"My Title\n\nalice smith, bob jones\n\n1 Intro\nBody here."
    outline = LLMOutline(entries=[
        OutlineEntry(kind="title", start_text="My Title"),
        OutlineEntry(kind="authors", start_text="alice smith", items=["Alice Invented"]),
        OutlineEntry(kind="section", start_text="1 Intro Body", label="1 Intro", clean_heading="Intro"),
    ])
    m = (await _processor(registry, LLMSectionDetector(StubLLMProvider(outline), 1000))
         .process_file("a.txt", text, structure)).manuscript
    assert m.authors == ["Alice Smith", "Bob Jones"]


async def test_unlocatable_anchor_is_reported_not_invented(registry, structure):
    text = b"Title\n\n1 Intro\nBody."
    outline = LLMOutline(entries=[
        OutlineEntry(kind="section", start_text="1 Intro Body", label="1 Intro"),
        OutlineEntry(kind="section", start_text="9 Hallucinated section text", label="9 Hallucinated"),
    ])
    result = await _processor(registry, LLMSectionDetector(StubLLMProvider(outline), 1000)) \
        .process_file("a.txt", text, structure)
    assert [s.heading for s in result.manuscript.sections] == ["Intro"]
    assert result.report.unmatched_anchors == ["9 Hallucinated section text"]
    assert result.manuscript.preamble == "Title"  # leading text kept, never dropped
    assert result.report.coverage < 1.0


async def test_heuristic_on_structured_plain_text(registry, structure):
    text = (
        "Edge Caching for Video Streaming\n"
        "Jane Doe and John Smith\n"
        "School of Computing, Example University\n\n"
        "Abstract—We cache video at the edge.\n\n"
        "Index Terms: caching, video\n\n"
        "I. INTRODUCTION\nVideo is big.\n\n"
        "II. RELATED WORK\nOthers tried.\n\n"
        "Materials and Methods\nWe did things.\n\n"
        "REFERENCES\n[1] A. B, Caching, 2020.\n[2] C. D, Video, 2021."
    ).encode()
    result = await _processor(registry, HeuristicSectionDetector()).process_file("p.txt", text, structure)
    m = result.manuscript
    assert m.title == "Edge Caching for Video Streaming"
    assert m.authors == ["Jane Doe", "John Smith"]
    assert m.affiliations == ["School of Computing, Example University"]
    assert m.abstract == "We cache video at the edge."
    assert m.keywords == ["caching", "video"]
    assert [(s.heading, s.source_heading) for s in m.sections] == [
        ("Introduction", "I. INTRODUCTION"),
        ("Related Work", "II. RELATED WORK"),
        ("Materials and Methods", "Materials and Methods"),
    ]
    assert m.references == ["A. B, Caching, 2020.", "C. D, Video, 2021."]
    assert result.report.coverage == 1.0 and result.report.warnings == []


async def test_latex_source_round_trip(registry, structure, sample_tex):
    result = await _processor(registry, HeuristicSectionDetector()).process_file("p.tex", sample_tex, structure)
    m = result.manuscript
    assert m.content_format == "latex"
    assert (m.title, m.authors) == ("Graph Neural Networks for Traffic Forecasting", ["Ada Lovelace", "Alan Turing"])
    assert m.keywords == ["graph neural networks", "traffic", "forecasting"]
    assert [(s.heading, s.level) for s in m.sections] == [
        ("Introduction", 1), ("Method", 1), ("Graph Construction", 2), ("Conclusion", 1)
    ]
    assert m.sections[0].content == "Traffic matters~\\cite{smith2020}.\n\nSecond paragraph with $x^2$."
    # citation keys are part of the author's LaTeX and are kept (\cite{smith2020} must keep working)
    assert m.references == [r"\bibitem{smith2020} J. Smith, ``Traffic,'' 2020.", r"\bibitem{doe2021} J. Doe, ``Graphs,'' 2021."]


async def test_auto_uses_rules_when_structured(registry, structure, sample_tex):
    llm = StubLLMProvider(SAMPLE_OUTLINE)
    detector = AutoSectionDetector(HeuristicSectionDetector(), LLMSectionDetector(llm, 1000), min_sections=2)
    result = await _processor(registry, detector).process_file("p.tex", sample_tex, structure)
    assert result.report.detector == "heuristic" and llm.calls == 0


async def test_auto_falls_back_to_llm_for_unstructured_text(registry, structure, sample_text):
    llm = StubLLMProvider(SAMPLE_OUTLINE)
    detector = AutoSectionDetector(HeuristicSectionDetector(), LLMSectionDetector(llm, 60_000), min_sections=2)
    result = await _processor(registry, detector).process_file("s.txt", sample_text, structure)
    assert result.report.detector == "llm" and llm.calls == 1


async def test_auto_survives_llm_failure(registry, structure, sample_text):
    llm = StubLLMProvider(error=RuntimeError("rate limited"))
    detector = AutoSectionDetector(HeuristicSectionDetector(), LLMSectionDetector(llm, 60_000), min_sections=2)
    result = await _processor(registry, detector).process_file("s.txt", sample_text, structure)
    assert result.report.detector == "heuristic (llm failed)"
    assert _words(sample_text.decode()) - _manuscript_words(result.manuscript) == Counter()


def test_assembler_without_any_structure_keeps_everything():
    from app.documents.models import ExtractedDocument, SourceFormat

    document = ExtractedDocument(filename="x.txt", source_format=SourceFormat.TEXT,
                                 content_format="plain", text="just words", blocks=[])
    manuscript, report = ManuscriptAssembler().assemble(document, DocumentOutline(detector="t", boundaries=[]))
    assert manuscript.preamble == "just words"
    assert report.coverage == 0.0 and "No structure detected" in report.warnings[0]


def test_out_of_order_parts_are_reported():
    from app.documents.models import ExtractedDocument, SourceFormat

    document = ExtractedDocument(filename="x.txt", source_format=SourceFormat.TEXT,
                                 content_format="plain", text="A intro text. B method text.", blocks=[])
    outline = DocumentOutline(detector="t", boundaries=[
        Boundary(kind=PartKind.SECTION, anchor="B method text", label="B method"),
        Boundary(kind=PartKind.SECTION, anchor="A intro text", label="A intro"),
    ])
    manuscript, report = ManuscriptAssembler().assemble(document, outline)
    assert report.unmatched_anchors == ["A intro text"]
    assert manuscript.preamble == "A intro text."
