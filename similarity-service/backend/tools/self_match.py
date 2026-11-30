"""
self_match.py — Leave the uploaded paper itself out of the comparison
======================================================================
If the uploaded paper is already indexed by Semantic Scholar (its published
version or its preprint), it comes back as a candidate and Tier 1 flags it
at ~99% — a match with itself, not plagiarism.

Candidates whose normalised title is (almost) identical to the uploaded
paper's title are excluded and reported in `FinalReport.excluded_sources`,
so the exclusion is visible to the user rather than silent.

Known trade-off: a submission that copies another paper's title AND content
would also be excluded. The report lists every exclusion so a reviewer can
spot that case; passage-level matching (plan milestone M3+) catches it
independently of titles.

Pure functions only (no model, no network) so they are easy to test.
"""

import re
import unicodedata
from difflib import SequenceMatcher

from models import CandidatePaper, ExcludedSource

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize_title(title: str) -> str:
    """Lower-case, strip accents and punctuation, collapse whitespace."""
    text = unicodedata.normalize("NFKD", title or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    return _NON_ALNUM.sub(" ", text).strip()


def title_similarity(a: str, b: str) -> float:
    """Similarity ratio in [0, 1] between two normalised titles."""
    na, nb = normalize_title(a), normalize_title(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return SequenceMatcher(None, na, nb).ratio()


def exclude_self_matches(
    title: str,
    candidates: list[CandidatePaper],
    min_similarity: float,
) -> tuple[list[CandidatePaper], list[ExcludedSource]]:
    """Split candidates into (kept, excluded-as-the-uploaded-paper)."""
    if not normalize_title(title):
        return list(candidates), []
    kept: list[CandidatePaper] = []
    excluded: list[ExcludedSource] = []
    for candidate in candidates:
        similarity = title_similarity(title, candidate.title)
        if similarity >= min_similarity:
            excluded.append(ExcludedSource(
                title=candidate.title,
                url=candidate.url,
                reason=f"Same title as the uploaded paper ({similarity:.0%} match) — "
                       "treated as the paper itself (published version or preprint).",
            ))
        else:
            kept.append(candidate)
    return kept, excluded
