"""Addressing one part of the paper: read it, replace ONLY it, prove nothing else changed."""

import pytest

from app.agent import content_parts as parts
from app.agent.content_parts import PartRef
from app.documents.models import Manuscript, Section

# paragraphs separated by different blank-line styles: they must survive edits byte for byte
INTRO = "First paragraph cites [1].\n\nSecond paragraph, plain.\n   \nThird one cites [2-4] and \\cite{smith,lee}."


def _paper() -> Manuscript:
    return Manuscript(
        content_format="plain", title="Edge Caching", authors=["Jane Doe"], affiliations=["Uni, India"],
        abstract="Short abstract.", keywords=["caching", "video"],
        sections=[Section(heading=h, source_heading=h, content=c)
                  for h, c in [("1 Introduction", INTRO), ("2 Results", "Faster [3].")]],
        references=["[1] A", "[2] B"],
    )


def test_outline_names_every_editable_part():
    outline = {p.id: p for p in parts.outline(_paper())}
    assert list(outline) == ["title", "abstract", "keywords", "section:0", "section:1", "reference:1", "reference:2"]
    assert (outline["section:0"].label, outline["section:0"].paragraphs) == ("1 Introduction", 3)


def test_replacing_one_paragraph_keeps_the_others_byte_for_byte():
    paper = _paper()
    ref = PartRef(part="section:0", paragraph=2)
    assert parts.read_part(paper, ref) == "Second paragraph, plain."
    edited = parts.replace_part(paper, ref, "A new second paragraph.")
    assert edited.sections[0].content == INTRO.replace("Second paragraph, plain.", "A new second paragraph.")
    parts.assert_only_changed(paper, edited, ref)
    assert paper.sections[0].content == INTRO  # input never mutated


def test_a_paragraph_edit_stays_one_paragraph():
    paper = _paper()
    ref = PartRef(part="section:0", paragraph=1)
    edited = parts.replace_part(paper, ref, "Split\n\ninto two")
    assert parts.outline(edited)[3].paragraphs == 3 and parts.read_part(edited, ref) == "Split into two"
    parts.assert_only_changed(paper, edited, ref)


@pytest.mark.parametrize("ref, text, field, expected", [
    (PartRef(part="title"), "  A   New  Title ", "title", "A New Title"),
    (PartRef(part="abstract"), "New abstract.", "abstract", "New abstract."),
    (PartRef(part="keywords"), "edge; caching, video", "keywords", ["edge", "caching", "video"]),
])
def test_front_matter_parts(ref, text, field, expected):
    paper = _paper()
    edited = parts.replace_part(paper, ref, text)
    assert getattr(edited, field) == expected
    parts.assert_only_changed(paper, edited, ref)


def test_any_change_outside_the_part_is_caught():
    paper = _paper()
    ref = PartRef(part="abstract")
    tampered = parts.replace_part(paper, ref, "New.").model_copy(update={"title": "Sneaky"})
    with pytest.raises(parts.UnexpectedChangeError):
        parts.assert_only_changed(paper, tampered, ref)
    other_paragraph = parts.replace_part(paper, PartRef(part="section:0", paragraph=3), "changed")
    with pytest.raises(parts.UnexpectedChangeError):
        parts.assert_only_changed(paper, other_paragraph, PartRef(part="section:0", paragraph=2))


@pytest.mark.parametrize("ref", [PartRef(part="section:9"), PartRef(part="section:0", paragraph=4),
                                 PartRef(part="figures"), PartRef(part="section:x")])
def test_unknown_parts_are_rejected(ref):
    with pytest.raises(parts.PartNotFoundError):
        parts.read_part(_paper(), ref)


def test_labels_read_naturally():
    paper = _paper()
    assert parts.label(paper, PartRef(part="abstract")) == "the abstract"
    assert parts.label(paper, PartRef(part="section:0", paragraph=2)) == "paragraph 2 of the “1 Introduction” section"


def test_citation_checks():
    assert parts.citations("see [1], [2-4] and [7, 9]") == {"1", "2", "3", "4", "7", "9"}
    assert parts.citations(r"as in \cite{smith,lee} and \citep[p.~3]{wu}") == {"smith", "lee", "wu"}
    assert parts.dropped_citations("A [1] and [2].", "A [2].") == ["1"]
    assert parts.dropped_citations("Same [1].", "Reworded [1].") == []


# ── adding and removing ───────────────────────────────────────

def _structured() -> Manuscript:
    """Sections with a subsection: 0 Intro, 1 Method, 2 └ Dataset, 3 Results."""
    rows = [("Introduction", 1, "Intro one [1].\n\nIntro two."), ("Method", 1, "Method text [2]."),
            ("Dataset", 2, "Data text."), ("Results", 1, "Results [3] and [4-5].")]
    return _paper().model_copy(update={
        "sections": [Section(heading=h, source_heading=h, level=lv, content=c) for h, lv, c in rows],
        "references": [f"Ref {n}" for n in range(1, 7)],
    })


def test_a_new_section_goes_after_the_anchor_and_its_subsections():
    paper = _structured()
    at = parts.section_insert_index(paper, PartRef(part="section:1"), "after")
    assert at == 3  # after Method AND its Dataset subsection
    edited = parts.insert_section(paper, at, "Limitations", "Some limits.", level=1)
    assert [s.heading for s in edited.sections] == ["Introduction", "Method", "Dataset", "Limitations", "Results"]
    parts.assert_only_section_inserted(paper, edited, at)
    assert parts.section_insert_index(paper, PartRef(part="section:1"), "before") == 1
    assert parts.section_insert_index(paper, PartRef(part="abstract"), "after") == 0
    assert parts.section_insert_index(paper, None, "after") == 4


def test_removing_a_section_takes_its_subsections():
    paper = _structured()
    edited, count = parts.remove_section(paper, 1)
    assert count == 2 and [s.heading for s in edited.sections] == ["Introduction", "Results"]
    parts.assert_only_section_removed(paper, edited, 1, count)


@pytest.mark.parametrize("after, number, expected", [
    (0, 1, "New.\n\nIntro one [1].\n\nIntro two."),
    (1, 2, "Intro one [1].\n\nNew.\n\nIntro two."),
    (None, 3, "Intro one [1].\n\nIntro two.\n\nNew."),
])
def test_inserting_a_paragraph_leaves_the_others_untouched(after, number, expected):
    paper = _structured()
    edited, got = parts.insert_paragraph(paper, 0, after, "New.")
    assert (got, edited.sections[0].content) == (number, expected)
    parts.assert_only_paragraph_inserted(paper, edited, 0, number)


def test_removing_a_paragraph():
    paper = _structured()
    for number, expected in [(1, "Intro two."), (2, "Intro one [1].")]:
        edited = parts.remove_paragraph(paper, 0, number)
        assert edited.sections[0].content == expected
        parts.assert_only_paragraph_removed(paper, edited, 0, number)
    with pytest.raises(parts.PartNotFoundError, match="only paragraph"):
        parts.remove_paragraph(paper, 1, 1)


def test_reference_parts_keep_their_bibitem_key():
    paper = _paper().model_copy(update={"references": [r"\bibitem{smith} J. Smith, Old title, 2019."]})
    ref = PartRef(part="reference:1")
    assert parts.read_part(paper, ref) == "J. Smith, Old title, 2019."
    edited = parts.replace_part(paper, ref, "J. Smith, New title, 2020.")
    assert edited.references == [r"\bibitem{smith} J. Smith, New title, 2020."]
    parts.assert_only_changed(paper, edited, ref)
    assert parts.label(paper, ref) == "reference [1]"


def test_adding_references_numbered_or_keyed():
    plain, number = parts.add_reference(_paper(), "C, New, 2024.")
    assert (number, plain.references[-1]) == (3, "C, New, 2024.")
    keyed, _ = parts.add_reference(_paper().model_copy(update={"references": [r"\bibitem{ref2} B"]}), "New")
    assert keyed.references[-1] == r"\bibitem{ref3} New"  # a fresh key, never a clash
    parts.assert_only_reference_added(_paper(), plain)


def test_removing_an_uncited_reference_renumbers_later_citations():
    paper = _structured()
    assert parts.citing_parts(paper, 3) == ["paragraph 1 of the “Results” section"]
    assert parts.citing_parts(paper, 6) == []
    edited = parts.remove_reference(paper, 6)  # last one: nothing to renumber
    assert edited.references == paper.references[:5] and edited.sections == paper.sections
    paper = paper.model_copy(update={"sections": [*paper.sections[:3], paper.sections[3].model_copy(
        update={"content": "Results [3] and [5-6]."})]})
    edited = parts.remove_reference(paper, 4)  # uncited: [5-6] → [4-5]
    assert edited.sections[3].content == "Results [3] and [4-5]."
    parts.assert_only_reference_removed(paper, edited, 4)


def test_unknown_citations():
    paper = _structured()  # 6 references
    assert parts.unknown_citations(paper, "as shown [2], [7] and [9-10]") == ["7", "9", "10"]
