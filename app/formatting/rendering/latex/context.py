"""
context.py — View model for LaTeX templates
==============================================
Everything a template needs, already escaped and decided. Templates only
lay values out — they contain no escaping and no journal logic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from app.documents.models import Manuscript
from app.formatting.rendering.latex import escaping
from app.journals.models import JournalRequirements

_SECTION_COMMANDS = {1: "section", 2: "subsection", 3: "subsubsection", 4: "paragraph"}


@dataclass(frozen=True)
class Affiliation:
    text: str
    institution: str  # for classes needing separate fields (acmart)
    country: Optional[str]  # None when the source does not state it — never guessed


@dataclass(frozen=True)
class AuthorBlock:
    name: str
    affiliation_index: Optional[int]  # 1-based index into LatexContext.affiliations; None = unknown


@dataclass(frozen=True)
class RenderSection:
    command: str  # 'section', 'subsection', ... ('*' = unnumbered); '' = no heading
    heading: str
    body: str


@dataclass(frozen=True)
class LatexContext:
    # class & preamble
    document_class: str
    class_options: list[str]
    packages: list[str]
    margins: Optional[str]
    line_spacing: float
    columns: int
    font_size_pt: int
    paper: str
    line_numbers: bool
    anonymous: bool
    # front matter
    title: str
    authors: list[AuthorBlock]
    affiliations: list[str]
    affiliation_parts: list[Affiliation]
    abstract: str
    keywords: list[str]
    keywords_label: str
    # body & back matter
    sections: list[RenderSection]
    references: list[str] = field(default_factory=list)


def split_affiliation(affiliation: str) -> Affiliation:
    """'Institution, City, Country' → institution 'Institution, City', country 'Country'."""
    if "," not in affiliation:
        return Affiliation(affiliation, affiliation, None)
    institution, country = affiliation.rsplit(",", 1)
    return Affiliation(affiliation, institution.strip(), country.strip())


def _author_blocks(names: list[str], affiliations: list[str]) -> list[AuthorBlock]:
    """
    Link authors to affiliations only when that is unambiguous: one shared
    affiliation. Equal counts are NOT a mapping ('Dept. of CS' + 'University
    of X' are often one affiliation) — then affiliations render as a shared block.
    """
    index = 1 if len(affiliations) == 1 else None
    return [AuthorBlock(name, index) for name in names]


def _section_command(level: int, heading: str, requirements: JournalRequirements) -> str:
    depth = min(max(level, 1), requirements.structure.max_heading_depth)
    command = _SECTION_COMMANDS[min(depth, max(_SECTION_COMMANDS))]
    unnumbered = any(
        heading.strip().casefold() == name.casefold()
        for name in requirements.structure.unnumbered_sections
    )
    return f"{command}*" if unnumbered else command


def build_context(manuscript: Manuscript, requirements: JournalRequirements) -> LatexContext:
    fmt = manuscript.content_format
    layout, submission = requirements.layout, requirements.submission
    authors = [escaping.inline(a, fmt) for a in manuscript.authors]
    affiliations = [escaping.inline(a, fmt) for a in manuscript.affiliations]

    # Text the author placed before the first detected part is never dropped
    sections = []
    if manuscript.preamble.strip():
        sections.append(RenderSection("", "", escaping.body(manuscript.preamble, fmt)))
    sections += [
        RenderSection(
            command=_section_command(s.level, s.heading, requirements),
            heading=escaping.inline(s.heading, fmt),
            body=escaping.body(s.content, fmt),
        )
        for s in manuscript.sections
    ]

    return LatexContext(
        document_class=requirements.template.document_class,
        class_options=list(requirements.template.class_options),
        packages=list(requirements.template.packages),
        margins=layout.margins,
        line_spacing=layout.line_spacing,
        columns=layout.columns,
        font_size_pt=layout.font_size_pt,
        paper=layout.paper,
        line_numbers=submission.line_numbers,
        anonymous=submission.double_blind,
        title=escaping.inline(manuscript.title, fmt),
        authors=_author_blocks(authors, affiliations),
        affiliations=affiliations,
        affiliation_parts=[split_affiliation(a) for a in affiliations],
        abstract=escaping.body(manuscript.abstract, fmt),
        keywords=[escaping.inline(k, fmt) for k in manuscript.keywords],
        keywords_label=escaping.escape_text(requirements.front_matter.keywords.label),
        sections=sections,
        references=[escaping.inline(r, fmt) for r in manuscript.references],
    )
