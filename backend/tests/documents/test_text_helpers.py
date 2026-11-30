"""Matching helpers and list splitting."""

import pytest

from app.documents.structuring.splitting import split_keywords, split_people, split_references
from app.documents.structuring.text_utils import (
    find_anchor,
    numbering_level,
    same_words,
    smart_title,
    strip_label,
    strip_numbering,
)


def test_find_anchor_ignores_case_and_whitespace():
    text = "Intro text.\n\n2   METHODOLOGY\nour approach"
    assert find_anchor(text, "2 methodology our approach") == text.index("2   METHODOLOGY")


def test_find_anchor_tolerates_llm_copy_errors_in_the_tail():
    text = "foo bar 1 introduction the fourth industrial revolution"
    assert find_anchor(text, "1 introduction the fifth revolution") == text.index("1 introduction")


def test_find_anchor_respects_start_and_minimum():
    text = "results here. results again"
    assert find_anchor(text, "results", start=5) == text.index("results again")
    assert find_anchor(text, "missing words entirely") is None


@pytest.mark.parametrize(
    "region, label, expected",
    [
        ("Abstract—We study X.", "Abstract", "We study X."),
        ("abstract: we study x", "abstract", "we study x"),
        ("1   Introduction\nBody", "1 introduction", "Body"),
        ("Body without label", "Results", "Body without label"),
        ("Body", "", "Body"),
    ],
)
def test_strip_label(region, label, expected):
    assert strip_label(region, label) == expected


def test_numbering():
    assert strip_numbering("2.1 Data Collection") == "Data Collection"
    assert strip_numbering("IV. RESULTS") == "RESULTS"
    assert (numbering_level("2"), numbering_level("2.1 Data"), numbering_level("IV. X")) == (None, 2, 1)
    assert numbering_level("Introduction") is None


def test_same_words_and_smart_title():
    assert same_words("Related Work", "related  work:")
    assert not same_words("Results", "Experimental Findings")
    assert smart_title("deep learning for the win") == "Deep Learning for the Win"
    assert smart_title("RELATED WORK") == "Related Work"
    assert smart_title("Deep learning in NLP") == "Deep learning in NLP"  # author casing kept


def test_split_people_and_keywords():
    assert split_people("Jane Doe, John Smith and Ada Lovelace") == ["Jane Doe", "John Smith", "Ada Lovelace"]
    assert split_keywords("graphs; traffic, forecasting.") == ["graphs", "traffic", "forecasting"]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("[1] A, x. [2] B, y.", ["A, x.", "B, y."]),
        ("1. A, x.\n2. B, y.", ["A, x.", "B, y."]),
        ("A, x.\n\nB, y.", ["A, x.", "B, y."]),
        ("1 lee j 2014 industry 4 0 letters 2 zhao r 2019 survey", ["lee j 2014 industry 4 0 letters", "zhao r 2019 survey"]),
        ("Only one reference.", ["Only one reference."]),
    ],
)
def test_split_references(text, expected):
    assert split_references(text) == expected
