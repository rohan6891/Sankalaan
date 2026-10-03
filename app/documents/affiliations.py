"""
affiliations.py — Interpreting free-text affiliations
========================================================
Manuscripts store affiliations as written ('Institution, City, Country').
Some classes need the parts separately (acmart's \\country) and some
journals require a country — both use this single rule.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Affiliation:
    text: str
    institution: str
    country: Optional[str]  # None when the text does not state it — never guessed


def split_affiliation(affiliation: str) -> Affiliation:
    """'Institution, City, Country' → institution 'Institution, City', country 'Country'."""
    if "," not in affiliation:
        return Affiliation(affiliation, affiliation, None)
    institution, country = affiliation.rsplit(",", 1)
    return Affiliation(affiliation, institution.strip(), country.strip())
