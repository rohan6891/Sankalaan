"""
content_parts.py — Addressing and changing ONE part of the paper (deterministic, no LLM)
=========================================================================================
Content edits must change exactly what the user named and nothing else.
So the paper is split into addressable parts:

    title · abstract · keywords · section:<n> [paragraph <p>] · reference:<n>

* `read_part` returns one part's text (all an LLM ever has to rewrite) and
  `replace_part` puts new text back into ONLY that part.
* Structural edits — insert/remove a section, a paragraph or a reference —
  are pure functions too.
* Every change has a guard (`assert_*`) that proves the rest of the paper is
  byte-for-byte identical before a result is accepted.

Sections are 0-based (`section:0`), paragraphs and references 1-based, as
people count them ("the second paragraph", "reference [3]").
"""

from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel

from app.documents import Manuscript, Section

_PARAGRAPH_BREAK = re.compile(r"(\n[ \t]*\n\s*)")  # captured, so splitting keeps the exact separators
_NEW_PARAGRAPH = "\n\n"
_BIBITEM = re.compile(r"^\s*\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}\s*")
_NUMBERED_CITE = re.compile(r"\[(\d+(?:\s*[-–,]\s*\d+)*)\]")
_LATEX_CITE = re.compile(r"\\cite[pt]?\*?(?:\[[^\]]*\])?\{([^}]*)\}")

Position = Literal["before", "after"]


class PartRef(BaseModel):
    """Address of one editable part; `paragraph` (1-based) narrows a section to one paragraph."""

    part: str  # "title" | "abstract" | "keywords" | "section:<index>" | "reference:<number>"
    paragraph: Optional[int] = None


class PartInfo(BaseModel):
    """One line of the outline shown to the instruction interpreter."""

    id: str
    label: str
    words: int
    paragraphs: int


class PartNotFoundError(ValueError):
    pass


class UnexpectedChangeError(AssertionError):
    """An edit touched something outside the part it was allowed to change."""


def _words(text: str) -> int:
    return len(text.split())


def _paragraphs(text: str) -> list[str]:
    """Text split into paragraphs and the separators between them: [p1, sep, p2, sep, p3]."""
    return _PARAGRAPH_BREAK.split(text.strip("\n"))


def paragraph_texts(text: str) -> list[str]:
    return [p for p in _paragraphs(text)[::2] if p.strip()]


# ── addressing ────────────────────────────────────────────────

def outline(m: Manuscript) -> list[PartInfo]:
    parts = [PartInfo(id="title", label="Title", words=_words(m.title), paragraphs=1)]
    if m.abstract:
        parts.append(PartInfo(id="abstract", label="Abstract", words=_words(m.abstract),
                              paragraphs=len(paragraph_texts(m.abstract))))
    if m.keywords:
        parts.append(PartInfo(id="keywords", label="Keywords", words=len(m.keywords), paragraphs=1))
    for index, section in enumerate(m.sections):
        indent = "  " * (section.level - 1)
        parts.append(PartInfo(id=f"section:{index}", label=f"{indent}{section.heading}", words=_words(section.content),
                              paragraphs=len(paragraph_texts(section.content))))
    for number, entry in enumerate(m.references, start=1):
        body = reference_body(entry)
        parts.append(PartInfo(id=f"reference:{number}", label=body[:70] + ("…" if len(body) > 70 else ""),
                              words=_words(body), paragraphs=1))
    return parts


def label(m: Manuscript, ref: PartRef) -> str:
    """Human name of a part, e.g. 'the abstract', 'paragraph 2 of the “1 Introduction” section'."""
    if ref.part in ("title", "abstract", "keywords"):
        name = f"the {ref.part}"
    elif ref.part.startswith("reference:"):
        return f"reference [{_reference_number(m, ref)}]"
    else:
        name = section_label(m, _section_index(m, ref))
    return f"paragraph {ref.paragraph} of {name}" if ref.paragraph else name


def section_label(m: Manuscript, index: int) -> str:
    return f"the “{m.sections[index].heading}” section"


def _index(ref: PartRef) -> int:
    try:
        return int(ref.part.split(":", 1)[1])
    except (IndexError, ValueError):
        raise PartNotFoundError(f"Unknown part '{ref.part}'") from None


def _section_index(m: Manuscript, ref: PartRef) -> int:
    index = _index(ref)
    if not ref.part.startswith("section:") or not 0 <= index < len(m.sections):
        raise PartNotFoundError(f"There is no section {ref.part}")
    return index


def section_index(m: Manuscript, ref: PartRef) -> int:
    return _section_index(m, ref)


def _reference_number(m: Manuscript, ref: PartRef) -> int:
    number = _index(ref)
    if not 1 <= number <= len(m.references):
        raise PartNotFoundError(f"There is no reference [{number}] (the paper has {len(m.references)})")
    return number


def reference_key(entry: str) -> Optional[str]:
    """The citation key of a '\\bibitem{key} …' entry (LaTeX papers); None for plain numbered entries."""
    match = _BIBITEM.match(entry)
    return match.group(1) if match else None


def reference_body(entry: str) -> str:
    return _BIBITEM.sub("", entry, count=1).strip()


def _whole(m: Manuscript, ref: PartRef) -> str:
    if ref.part == "title":
        return m.title
    if ref.part == "abstract":
        return m.abstract
    if ref.part == "keywords":
        return ", ".join(m.keywords)
    if ref.part.startswith("section:"):
        return m.sections[_section_index(m, ref)].content
    if ref.part.startswith("reference:"):
        return reference_body(m.references[_reference_number(m, ref) - 1])
    raise PartNotFoundError(f"Unknown part '{ref.part}'")


def read_part(m: Manuscript, ref: PartRef) -> str:
    text = _whole(m, ref)
    if ref.paragraph is None:
        return text
    if not ref.part.startswith(("section:", "abstract")):
        raise PartNotFoundError(f"{label(m, PartRef(part=ref.part))} has no paragraphs")
    paragraphs = _paragraphs(text)[::2]
    if not 1 <= ref.paragraph <= len(paragraphs):
        raise PartNotFoundError(f"{label(m, PartRef(part=ref.part))} has {len(paragraphs)} paragraph(s)")
    return paragraphs[ref.paragraph - 1]


# ── rewriting one part ────────────────────────────────────────

def _replace_paragraph(text: str, number: int, new: str) -> str:
    pieces = _paragraphs(text)
    pieces[2 * (number - 1)] = new
    leading = text[: len(text) - len(text.lstrip("\n"))]
    trailing = text[len(text.rstrip("\n")):]
    return leading + "".join(pieces) + trailing


def _put(m: Manuscript, ref: PartRef, text: str) -> Manuscript:
    """Write `text` into `ref` exactly as given (no clean-up)."""
    if ref.paragraph is not None:
        text = _replace_paragraph(_whole(m, ref), ref.paragraph, text)
    if ref.part == "title":
        return m.model_copy(update={"title": text})
    if ref.part == "abstract":
        return m.model_copy(update={"abstract": text})
    if ref.part == "keywords":
        return m.model_copy(update={"keywords": [k.strip() for k in re.split(r"[;,\n]", text) if k.strip()]})
    if ref.part.startswith("reference:"):
        number = _reference_number(m, ref)
        entry = m.references[number - 1]
        prefix = entry[: len(entry) - len(_BIBITEM.sub("", entry, count=1))]  # the '\bibitem{key} ' stays
        references = list(m.references)
        references[number - 1] = prefix + text
        return m.model_copy(update={"references": references})
    index = _section_index(m, ref)
    sections = list(m.sections)
    sections[index] = sections[index].model_copy(update={"content": text})
    return m.model_copy(update={"sections": sections})


def _clean(text: str, single_line: bool = False, single_paragraph: bool = False) -> str:
    if single_line:
        return " ".join(text.split())
    text = text.strip()
    return _PARAGRAPH_BREAK.sub(" ", text) if single_paragraph else text


def replace_part(m: Manuscript, ref: PartRef, new_text: str) -> Manuscript:
    """A NEW manuscript where only `ref` holds `new_text` (inputs are never mutated)."""
    read_part(m, ref)  # validates the address (and the paragraph number)
    single_line = ref.part == "title" or ref.part.startswith("reference:")
    # one paragraph stays one paragraph — the others keep their numbers
    return _put(m, ref, _clean(new_text, single_line, single_paragraph=ref.paragraph is not None))


# ── adding and removing sections, paragraphs, references ──────

def subtree_end(m: Manuscript, index: int) -> int:
    """Index just past section `index` and its subsections."""
    level = m.sections[index].level
    return next((j for j in range(index + 1, len(m.sections)) if m.sections[j].level <= level), len(m.sections))


def section_insert_index(m: Manuscript, anchor: Optional[PartRef], position: Position) -> int:
    """Where a new section goes: before/after the anchor section (after = after its subsections too)."""
    if anchor is None or anchor.part == "references":
        return len(m.sections)
    if anchor.part in ("title", "abstract", "keywords"):
        return 0
    index = _section_index(m, anchor)
    return index if position == "before" else subtree_end(m, index)


def insert_section(m: Manuscript, at: int, heading: str, content: str, level: int = 1) -> Manuscript:
    heading = " ".join(heading.split()) or "New section"
    sections = list(m.sections)
    sections.insert(at, Section(heading=heading, source_heading=heading, level=level, content=_clean(content)))
    return m.model_copy(update={"sections": sections})


def remove_section(m: Manuscript, index: int) -> tuple[Manuscript, int]:
    """Remove a section with its subsections; returns the paper and how many sections went."""
    end = subtree_end(m, index)
    return m.model_copy(update={"sections": m.sections[:index] + m.sections[end:]}), end - index


def insert_paragraph(m: Manuscript, index: int, after: Optional[int], text: str) -> tuple[Manuscript, int]:
    """Insert one paragraph into section `index` after paragraph `after` (0 = first, None = last).
    Returns the paper and the new paragraph's number."""
    content = m.sections[index].content
    new = _clean(text, single_paragraph=True)
    if not content.strip():
        number, updated = 1, new
    else:
        pieces = _paragraphs(content)
        count = len(pieces[::2])
        after = count if after is None else after
        if not 0 <= after <= count:
            raise PartNotFoundError(f"{section_label(m, index)} has {count} paragraph(s)")
        number = after + 1
        if after == 0:
            pieces = [new, _NEW_PARAGRAPH, *pieces]
        else:
            cut = 2 * after - 1  # just past paragraph `after`
            pieces = [*pieces[:cut], _NEW_PARAGRAPH, new, *pieces[cut:]]
        updated = "".join(pieces)
    sections = list(m.sections)
    sections[index] = sections[index].model_copy(update={"content": updated})
    return m.model_copy(update={"sections": sections}), number


def remove_paragraph(m: Manuscript, index: int, number: int) -> Manuscript:
    pieces = _paragraphs(m.sections[index].content)
    count = len(pieces[::2])
    if not 1 <= number <= count:
        raise PartNotFoundError(f"{section_label(m, index)} has {count} paragraph(s)")
    if count == 1:
        raise PartNotFoundError(f"that is the only paragraph of {section_label(m, index)} — remove the section instead")
    at = 2 * (number - 1)
    if number < count:
        del pieces[at: at + 2]  # the paragraph and the break after it
    else:
        del pieces[at - 1: at + 1]  # the last paragraph and the break before it
    sections = list(m.sections)
    sections[index] = sections[index].model_copy(update={"content": "".join(pieces)})
    return m.model_copy(update={"sections": sections})


def add_reference(m: Manuscript, text: str) -> tuple[Manuscript, int]:
    """Append a bibliography entry (keyed like the others in LaTeX papers); returns its number."""
    body = _clean(text, single_line=True)
    keys = {reference_key(r) for r in m.references} - {None}
    if keys:
        n = len(m.references) + 1
        while f"ref{n}" in keys:
            n += 1
        body = f"\\bibitem{{ref{n}}} {body}"
    return m.model_copy(update={"references": [*m.references, body]}), len(m.references) + 1


def _cited_text_parts(m: Manuscript) -> list[tuple[str, str]]:
    """(label, text) of every part that can cite references."""
    found = [("the abstract", m.abstract)] if m.abstract else []
    for index, section in enumerate(m.sections):
        for p, text in enumerate(_paragraphs(section.content)[::2], start=1):
            found.append((f"paragraph {p} of {section_label(m, index)}", text))
    return found


def citing_parts(m: Manuscript, number: int) -> list[str]:
    """Where reference [number] is cited (by number, or by its \\cite key)."""
    entry = m.references[number - 1]
    key = reference_key(entry) or str(number)
    return [name for name, text in _cited_text_parts(m) if key in citations(text)]


def _renumber(text: str, removed: int) -> str:
    """Shift numeric citations after a removed reference down by one: [5] → [4], [3-6] → [3-5]."""
    def shift(match: re.Match) -> str:
        return re.sub(r"\d+", lambda d: str(int(d.group()) - 1) if int(d.group()) > removed else d.group(), match.group(0))
    return _NUMBERED_CITE.sub(shift, text)


def remove_reference(m: Manuscript, number: int) -> Manuscript:
    """Remove an UNCITED reference; numbered citations after it shift down (keyed ones need nothing)."""
    references = m.references[: number - 1] + m.references[number:]
    if reference_key(m.references[number - 1]):
        return m.model_copy(update={"references": references})
    sections = [s.model_copy(update={"content": _renumber(s.content, number)}) for s in m.sections]
    return m.model_copy(update={"references": references, "abstract": _renumber(m.abstract, number),
                                "sections": sections})


# ── citation checks ───────────────────────────────────────────

def citations(text: str) -> set[str]:
    """Citation keys in a passage: '[2-4]' → {'2','3','4'}, '\\cite{a,b}' → {'a','b'}."""
    keys: set[str] = set()
    for group in _NUMBERED_CITE.findall(text):
        for item in re.split(r"\s*,\s*", group):
            bounds = [int(n) for n in re.split(r"\s*[-–]\s*", item)]
            keys.update(str(n) for n in range(bounds[0], bounds[-1] + 1))
    for group in _LATEX_CITE.findall(text):
        keys.update(key.strip() for key in group.split(",") if key.strip())
    return keys


def dropped_citations(before: str, after: str) -> list[str]:
    """Citations the original passage had and the edited one lost."""
    return sorted(citations(before) - citations(after))


def unknown_citations(m: Manuscript, text: str) -> list[str]:
    """Citations in `text` that point at no entry of the paper's reference list."""
    known = {str(n) for n in range(1, len(m.references) + 1)} | {reference_key(r) for r in m.references} - {None}
    return sorted(citations(text) - known, key=lambda c: (not c.isdigit(), int(c) if c.isdigit() else c))


# ── guards: everything outside the change is byte-for-byte identical ──

def _require(expected: Manuscript, after: Manuscript, what: str) -> None:
    if expected.model_dump() != after.model_dump():
        raise UnexpectedChangeError(f"{what} changed other parts of the paper")


def assert_only_changed(before: Manuscript, after: Manuscript, ref: PartRef) -> None:
    """`after` differs from `before` in `ref` alone (and only its paragraph, if given)."""
    if ref.part == "keywords" and ref.paragraph is None:
        restored = after.model_copy(update={"keywords": before.keywords})
    else:
        restored = _put(after, ref, read_part(before, ref))
    _require(before, restored, f"An edit of {ref.part}")


def assert_only_section_inserted(before: Manuscript, after: Manuscript, at: int) -> None:
    _require(before, after.model_copy(update={"sections": after.sections[:at] + after.sections[at + 1:]}),
             "Adding a section")


def assert_only_section_removed(before: Manuscript, after: Manuscript, index: int, count: int) -> None:
    _require(before.model_copy(update={"sections": before.sections[:index] + before.sections[index + count:]}),
             after, "Removing a section")


def assert_only_paragraph_inserted(before: Manuscript, after: Manuscript, index: int, number: int) -> None:
    paragraphs = paragraph_texts(after.sections[index].content)
    if paragraphs[: number - 1] + paragraphs[number:] != paragraph_texts(before.sections[index].content):
        raise UnexpectedChangeError("Adding a paragraph changed the other paragraphs")
    sections = list(after.sections)
    sections[index] = before.sections[index]
    _require(before, after.model_copy(update={"sections": sections}), "Adding a paragraph")


def assert_only_paragraph_removed(before: Manuscript, after: Manuscript, index: int, number: int) -> None:
    paragraphs = paragraph_texts(before.sections[index].content)
    if paragraph_texts(after.sections[index].content) != paragraphs[: number - 1] + paragraphs[number:]:
        raise UnexpectedChangeError("Removing a paragraph changed the other paragraphs")
    sections = list(after.sections)
    sections[index] = before.sections[index]
    _require(before, after.model_copy(update={"sections": sections}), "Removing a paragraph")


def assert_only_reference_added(before: Manuscript, after: Manuscript) -> None:
    _require(before, after.model_copy(update={"references": after.references[:-1]}), "Adding a reference")


def assert_only_reference_removed(before: Manuscript, after: Manuscript, number: int) -> None:
    """Only the entry went — and, for numbered citations, the numbers after it shifted down."""
    _require(remove_reference(before, number), after, "Removing a reference")
