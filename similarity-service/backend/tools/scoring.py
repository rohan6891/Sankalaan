"""
scoring.py — Score reporting and flagging rules (pure, no ML dependencies)
"""

from decimal import Decimal, ROUND_HALF_UP


def report_score(score: float) -> float:
    """Clamp to [0, 1] (MatchResult's range; negative cosine = no similarity) and round."""
    return round(min(max(score, 0.0), 1.0), 4)


def is_flagged(score: float, threshold: float) -> bool:
    """Flag on the score as displayed (one decimal percent, half-up — matches the UI's toFixed(1))."""
    percent = Decimal(str(report_score(score))) * Decimal("100")
    displayed = float(percent.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
    return displayed >= threshold * 100
