"""summary.py — The agent's closing message (deterministic, no LLM)."""

from __future__ import annotations

from typing import Optional

from app.journals.models import JournalRequirements
from app.validation import ValidationReport


def summarize(requirements: JournalRequirements, report: Optional[ValidationReport], notes: list[str]) -> str:
    lines = [f"Formatted for **{requirements.name}** ({requirements.article_type_label})."]
    if report is not None:
        if report.passed and report.warning_count == 0:
            lines.append("✓ All journal checks passed.")
        elif report.passed:
            lines.append(f"✓ All required checks passed ({report.warning_count} suggestion(s)).")
        else:
            lines.append(f"✗ {report.error_count} requirement(s) still not met.")
    if notes:
        lines += ["", "What I did:", *(f"- {note}" for note in notes)]
    if report is not None:
        errors = [f for f in report.failures if f.severity == "error"]
        warnings = [f for f in report.failures if f.severity == "warning"]
        if errors:
            lines += ["", "Still open:", *(f"- {f.message}" + (f" ({f.fix_hint})" if f.fix_hint else "") for f in errors)]
        if warnings:
            lines += ["", "Suggestions:", *(f"- {f.message}" for f in warnings)]
    return "\n".join(lines)
