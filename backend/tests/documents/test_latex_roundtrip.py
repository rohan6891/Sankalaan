"""
What we render reads back: the LaTeX each journal template produces is
extracted to the same manuscript. Recompiling a user's edits relies on
this — the edited version's content is read back from its LaTeX.
"""

import re

import pytest

from app.config import RenderingSettings
from app.documents.extraction.registry import ExtractorRegistry, default_extractors
from app.documents.models import Manuscript, Section
from app.documents.processor import DocumentProcessor
from app.documents.structuring.assembler import ManuscriptAssembler
from app.documents.structuring.heuristic import HeuristicSectionDetector
from app.formatting.rendering.latex.renderer import LatexRenderer

MANUSCRIPT = Manuscript(
    content_format="plain",
    title="Edge Caching for Video",
    authors=["Jane Doe"],
    affiliations=["Example University, India"],
    abstract="We cache video at the network edge. It reduces start-up delay.",
    keywords=["caching", "video"],
    sections=[
        Section(heading=heading, source_heading=heading, content=content)
        for heading, content in [
            ("Highlights", "Edge caching cuts delay.\n\nA simple policy."),
            ("Introduction", "Video is big."),
            ("Results", "Faster."),
            ("Funding", "Not applicable."),
        ]
    ],
    references=["A. B, Caching, 2020.", "C. D, Video, 2021."],
)


def _profiles(catalog):
    return [(journal.id, article.id) for journal in catalog.list_journals() for article in journal.article_types]


def _words(text: str) -> str:
    return " ".join(text.split())


@pytest.fixture(scope="module")
def reader() -> DocumentProcessor:
    return DocumentProcessor(ExtractorRegistry(default_extractors(), [".txt"]),  # LaTeX is read regardless
                             HeuristicSectionDetector(), ManuscriptAssembler(), 10**7)


async def test_every_template_reads_back_to_the_same_manuscript(catalog, reader):
    renderer = LatexRenderer(RenderingSettings().resolved_templates_dir)
    profiles = _profiles(catalog)
    assert len(profiles) > 1
    for journal_id, article_type in profiles:
        requirements = catalog.resolve(journal_id, article_type)
        latex = renderer.render(MANUSCRIPT, requirements).source
        back = (await reader.process_latex(latex, requirements.structure)).manuscript
        where = f"{journal_id}/{article_type}"

        assert (back.title, back.authors, back.affiliations, back.keywords) == (
            MANUSCRIPT.title, MANUSCRIPT.authors, MANUSCRIPT.affiliations, MANUSCRIPT.keywords), where
        assert _words(back.abstract) == MANUSCRIPT.abstract, where
        assert [(s.heading, _words(s.content)) for s in back.sections] == [
            (s.heading, _words(s.content)) for s in MANUSCRIPT.sections], where
        # references keep the citation key the renderer gave them, so \cite{} stays valid
        assert [re.sub(r"^\\bibitem\{[^}]*\}\s*", "", r) for r in back.references] == MANUSCRIPT.references, where
        assert not back.preamble.strip(), where
