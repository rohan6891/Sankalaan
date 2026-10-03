"""Pure helpers: manuscript edits and instruction setting parsing."""

import pytest

from app.agent import manuscript_edits as edits
from app.agent.instructions import SETTINGS
from app.documents.models import Manuscript, Section


def _m(*headings: str) -> Manuscript:
    return Manuscript(content_format="plain", sections=[Section(heading=h, source_heading=h, content="x") for h in headings])


def test_insert_required_section_respects_journal_order(catalog):
    req = catalog.resolve("generic")  # Introduction, Methodology, Results, Conclusion, References
    result = edits.insert_required_section(_m("Introduction", "Conclusion"), "Results", "R", req)
    assert [s.heading for s in result.sections] == ["Introduction", "Results", "Conclusion"]
    first = edits.insert_required_section(_m("Results"), "Introduction", "I", req)
    assert [s.heading for s in first.sections] == ["Introduction", "Results"]


def test_put_section_replaces_existing_and_never_mutates():
    original = _m("Highlights", "Introduction")
    updated = edits.put_section(original, "highlights", "new", "start")
    assert [s.content for s in updated.sections] == ["new", "x"]
    assert original.sections[0].content == "x"
    assert [s.heading for s in edits.put_section(original, "Funding", "-", "end").sections][-1] == "Funding"


@pytest.mark.parametrize("name, raw, expected", [
    ("columns", "1", 1), ("columns", "2", 2), ("font_size_pt", "11", 11), ("line_spacing", "1.5", 1.5),
    ("paper", "A4", "a4"), ("double_blind", "yes", True), ("line_numbers", "off", False),
])
def test_setting_parsing(name, raw, expected):
    assert SETTINGS[name].parse(raw) == expected


@pytest.mark.parametrize("name, raw", [("columns", "3"), ("paper", "a3"), ("double_blind", "maybe")])
def test_invalid_setting_values_rejected(name, raw):
    with pytest.raises(ValueError):
        SETTINGS[name].parse(raw)
