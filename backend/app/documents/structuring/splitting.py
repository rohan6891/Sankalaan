"""
splitting.py — Deterministic splitting of list-like regions
=============================================================
Authors, affiliations, keywords and references are split by their
punctuation/numbering. Used whenever no verified item list is available.
"""

from __future__ import annotations

import re

_PEOPLE_SEPARATORS = re.compile(r"\s*(?:\n|;|,|\band\b|&)\s*", re.IGNORECASE)
_KEYWORD_SEPARATORS = re.compile(r"\s*[,;·•\n]\s*")
_AFFILIATION_SEPARATORS = re.compile(r"\s*(?:\n|;)\s*")
_BRACKET_NUMBER = re.compile(r"(?=\[\d+\])")
_NUMBERED_LINE = re.compile(r"^\s*\d+[.)]?\s+", re.MULTILINE)


def _clean(items: list[str]) -> list[str]:
    """Trim separators around short list items (names, keywords)."""
    return [item.strip(" .,;") for item in items if item.strip(" .,;")]


def _entries(items: list[str]) -> list[str]:
    """Reference entries: whitespace only — punctuation is part of the citation."""
    return [" ".join(item.split()) for item in items if item.strip()]


def split_people(text: str) -> list[str]:
    return _clean(_PEOPLE_SEPARATORS.split(text))


def split_keywords(text: str) -> list[str]:
    return _clean(_KEYWORD_SEPARATORS.split(text))


def split_affiliations(text: str) -> list[str]:
    return _clean(_AFFILIATION_SEPARATORS.split(text))


def _split_inline_numbered(text: str) -> list[str]:
    """'1 lee j ... 2 zhao r ...' — consecutive integers starting at 1."""
    if not re.match(r"\s*1\s", text):
        return []
    starts = [0]
    number = 2
    while True:
        match = re.compile(rf"(?<=\s){number}\s").search(text, starts[-1] + 1)
        if not match:
            break
        starts.append(match.start())
        number += 1
    if len(starts) < 2:
        return []
    bounds = starts + [len(text)]
    return [re.sub(r"^\s*\d+\s+", "", text[a:b]) for a, b in zip(bounds, bounds[1:])]


def split_references(text: str) -> list[str]:
    """Split a reference list by the strongest signal present."""
    text = text.strip()
    if not text:
        return []
    if len(re.findall(r"\[\d+\]", text)) >= 2:
        return _entries([re.sub(r"^\[\d+\]\s*", "", p) for p in _BRACKET_NUMBER.split(text)])
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    if len(paragraphs) >= 2:
        return _entries(paragraphs)
    if len(_NUMBERED_LINE.findall(text)) >= 2:
        return _entries(_NUMBERED_LINE.split(text))
    lines = [line for line in text.split("\n") if line.strip()]
    if len(lines) >= 2:
        return _entries(lines)
    return _entries(_split_inline_numbered(text)) or [text]
