"""Score reporting: clamped to MatchResult's [0, 1] range; flagging matches the UI's rounding."""

import pytest

from models import MatchResult, MatchTier
from tools.scoring import is_flagged, report_score


@pytest.mark.parametrize("raw, expected", [(-0.2, 0.0), (0.0, 0.0), (0.876543, 0.8765), (1.0000001, 1.0)])
def test_report_score_clamps_and_rounds(raw, expected):
    assert report_score(raw) == expected


def test_negative_cosine_no_longer_breaks_match_result():
    # similarity_score has ge=0 — an unclamped negative cosine used to raise ValidationError
    MatchResult(source_text="x", source_type=MatchTier.MICRO, matched_paper_title="y",
                similarity_score=report_score(-0.05), is_flagged=False)


@pytest.mark.parametrize("score, flagged", [
    (0.8500, True),
    (0.84951, True),   # displayed as 85.0%
    (0.8494, False),   # displayed as 84.9%
    (0.20, False),
])
def test_is_flagged_uses_displayed_percentage(score, flagged):
    assert is_flagged(score, 0.85) is flagged
