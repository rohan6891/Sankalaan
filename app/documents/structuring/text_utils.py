"""
text_utils.py — Matching and cleanup helpers for structuring
===============================================================
All matching is case- and whitespace-insensitive, so anchors survive
line wraps, double spaces and capitalisation differences.
"""

from __future__ import annotations

import re
from typing import Optional

_SPACE = re.compile(r"\s+")
_NUMBERING = re.compile(r"^\s*(?:\d+(?:\.\d+)*\.?|[IVXLC]+\.|[A-Z]\.)\s+(?=\S)")
_LABEL_SEPARATORS = " \t\n:.-—–|"
_SMALL_WORDS = {
    "a", "an", "and", "as", "at", "but", "by", "for", "in", "nor", "of",
    "on", "or", "the", "to", "via", "vs", "with", "from", "into",
}


def _normalized_with_map(text: str) -> tuple[str, list[int]]:
    """Casefolded text with whitespace runs collapsed + map back to original indices."""
    chars: list[str] = []
    index_map: list[int] = []
    previous_space = False
    for index, char in enumerate(text):
        if char.isspace():
            if previous_space or not chars:
                continue
            chars.append(" ")
            previous_space = True
        else:
            chars.append(char.casefold())
            previous_space = False
        index_map.append(index)
    return "".join(chars), index_map


def normalize(text: str) -> str:
    return _SPACE.sub(" ", text).strip().casefold()


def find_anchor(text: str, anchor: str, start: int = 0, min_words: int = 3) -> Optional[int]:
    """
    Offset in `text` (at or after `start`) where `anchor` begins.
    If the full anchor is not found, progressively shorter prefixes are
    tried (never fewer than `min_words` words) to tolerate small LLM copy errors.
    """
    haystack, index_map = _normalized_with_map(text)
    norm_start = next((i for i, original in enumerate(index_map) if original >= start), len(haystack))
    words = normalize(anchor).split(" ")
    for size in range(len(words), max(min(min_words, len(words)), 1) - 1, -1):
        needle = " ".join(words[:size])
        if not needle:
            continue
        position = haystack.find(needle, norm_start)
        if position != -1:
            return index_map[position]
    return None


def label_start_before(text: str, position: int, label: str, floor: int = 0) -> Optional[int]:
    """
    If `label` (case/whitespace-insensitive) ends right before `position`,
    return where the label starts; otherwise None.
    """
    window_start = max(floor, position - len(label) * 2 - 10)
    window = text[window_start:position].rstrip()
    found = find_anchor(window, label, 0, min_words=len(label.split()))
    if found is None:
        return None
    rest = normalize(window[found:])
    return window_start + found if rest == normalize(label) else None


def strip_label(region: str, label: str) -> str:
    """Remove a leading heading label (e.g. 'Abstract—', '1 Introduction') from a region."""
    if not label.strip():
        return region.strip()
    position = find_anchor(region, label, 0, min_words=len(label.split()))
    if position is None or region[:position].strip():
        return region.strip()
    # walk past the label's characters in the original region
    remaining = normalize(label).replace(" ", "")
    cursor = position
    while remaining and cursor < len(region):
        char = region[cursor].casefold()
        if not char.isspace():
            if char != remaining[0]:
                break
            remaining = remaining[1:]
        cursor += 1
    return region[cursor:].lstrip(_LABEL_SEPARATORS).strip()


def strip_numbering(heading: str) -> str:
    """'2.1 Data Collection' → 'Data Collection', 'IV. RESULTS' → 'RESULTS'."""
    return _NUMBERING.sub("", heading).strip()


def numbering_level(heading: str) -> Optional[int]:
    """Level implied by a numbering prefix ('2' → 1, '2.1' → 2, 'IV.' → 1), else None."""
    match = _NUMBERING.match(heading)
    if not match:
        return None
    token = match.group(0).strip().rstrip(".")
    if re.fullmatch(r"\d+(?:\.\d+)*", token):
        return token.count(".") + 1
    return 1 if re.fullmatch(r"[IVXLC]+", token) else 2


def same_words(a: str, b: str) -> bool:
    """True if both strings have the same letters/digits ignoring case & punctuation."""
    squash = lambda s: re.sub(r"[^0-9a-z]", "", s.casefold())  # noqa: E731
    return bool(squash(a)) and squash(a) == squash(b)


def smart_title(text: str) -> str:
    """Title-case text that is ALL lower/upper case; keep author-chosen casing otherwise."""
    text = _SPACE.sub(" ", text).strip()
    if not text or not (text.islower() or text.isupper()):
        return text
    words = text.lower().split(" ")
    return " ".join(
        word if (0 < i < len(words) - 1 and word in _SMALL_WORDS) else word[:1].upper() + word[1:]
        for i, word in enumerate(words)
    )


def alnum_length(text: str) -> int:
    return sum(1 for char in text if char.isalnum())
