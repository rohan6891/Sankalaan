"""Bug 5: the uploaded paper must not be matched against itself."""

import pytest

from models import CandidatePaper
from tools.self_match import exclude_self_matches, normalize_title, title_similarity

TITLE = "Attention Is All You Need"


def _paper(title: str, pid: str = "p") -> CandidatePaper:
    return CandidatePaper(paper_id=pid, title=title, url=f"https://example.org/{pid}")


@pytest.mark.parametrize("raw, expected", [
    ("Attention Is All You Need", "attention is all you need"),
    ("  Attention   is all you need!  ", "attention is all you need"),
    ("Résumé: Naïve Bayes—Revisited", "resume naive bayes revisited"),
    ("", ""),
])
def test_normalize_title(raw, expected):
    assert normalize_title(raw) == expected


def test_case_and_punctuation_do_not_matter():
    assert title_similarity(TITLE, "attention is all you need.") == 1.0


def test_small_variation_still_counts_as_same_paper():
    # e.g. the preprint spells a word differently from the published version
    assert title_similarity(
        "BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding",
        "BERT - Pretraining of deep bidirectional transformers for language understanding",
    ) >= 0.9


def test_unrelated_titles_are_not_similar():
    assert title_similarity(TITLE, "BERT: Pre-training of Deep Bidirectional Transformers") < 0.5


def test_exclude_self_matches_splits_and_explains():
    candidates = [
        _paper("Attention Is All You Need", "self-published"),
        _paper("Attention is all you need.", "self-preprint"),
        _paper("Effective Approaches to Attention-based Neural Machine Translation", "other"),
    ]
    kept, excluded = exclude_self_matches(TITLE, candidates, min_similarity=0.9)

    assert [c.paper_id for c in kept] == ["other"]
    assert len(excluded) == 2
    assert all("uploaded paper" in e.reason for e in excluded)
    assert excluded[0].url == "https://example.org/self-published"


def test_empty_title_excludes_nothing():
    candidates = [_paper(TITLE)]
    kept, excluded = exclude_self_matches("", candidates, min_similarity=0.9)
    assert kept == candidates and excluded == []
