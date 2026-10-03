"""
manuscript_edits.py — Small, pure edits applied with the user's answers
==========================================================================
Every function returns a NEW Manuscript; inputs are never mutated.
"""

from __future__ import annotations

from typing import Literal

from app.documents import Manuscript, Section
from app.journals.models import JournalRequirements

Position = Literal["start", "end"]


def put_section(m: Manuscript, heading: str, content: str, position: Position) -> Manuscript:
    """Add a section, or replace the content of an existing one with the same heading."""
    sections = list(m.sections)
    for i, section in enumerate(sections):
        if section.heading.casefold() == heading.casefold():
            sections[i] = section.model_copy(update={"content": content})
            return m.model_copy(update={"sections": sections})
    new = Section(heading=heading, source_heading=heading, level=1, content=content)
    sections = [new, *sections] if position == "start" else [*sections, new]
    return m.model_copy(update={"sections": sections})


def insert_required_section(
    m: Manuscript, name: str, content: str, requirements: JournalRequirements
) -> Manuscript:
    """Insert a missing required section where the journal's order expects it."""
    order = requirements.structure.required_sections
    structure = requirements.structure
    index = order.index(name) if name in order else len(order)

    def position_of(canonical: str) -> int | None:
        return next((i for i, s in enumerate(m.sections) if structure.matches(canonical, s.heading)), None)

    before = [p for c in order[:index] if (p := position_of(c)) is not None]
    after = [p for c in order[index + 1:] if (p := position_of(c)) is not None]
    at = max(before) + 1 if before else (min(after) if after else len(m.sections))
    sections = list(m.sections)
    sections.insert(at, Section(heading=name, source_heading=name, level=1, content=content))
    return m.model_copy(update={"sections": sections})


def replace_affiliation(m: Manuscript, old: str, new: str) -> Manuscript:
    return m.model_copy(update={"affiliations": [new if a == old else a for a in m.affiliations]})
