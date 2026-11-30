"""
validator.py — Runs the formatting checks and builds the report
==================================================================
Used by the Formatting Agent (validate → fix loop), and later directly
by impact analysis (re-run only the scopes a change could affect) and by
final validation (all scopes).
"""

from __future__ import annotations

import logging
from typing import Iterable, Optional

from app.config import ValidationSettings
from app.validation.checks.base import FormattingCheck
from app.validation.models import CheckInfo, CheckResult, CheckScope, ValidationReport
from app.validation.subject import ValidationContext, ValidationSubject

logger = logging.getLogger(__name__)

ALL_SCOPES = frozenset(CheckScope)


class FormattingValidator:
    def __init__(self, checks: list[FormattingCheck], settings: ValidationSettings) -> None:
        disabled = set(settings.disabled_checks)
        self._checks = [check for check in checks if check.id not in disabled]
        self._settings = settings

    def _severity(self, check: FormattingCheck):
        return self._settings.severity_overrides.get(check.id, check.severity)

    def describe(self) -> list[CheckInfo]:
        return [
            CheckInfo(id=c.id, category=c.category, severity=self._severity(c),
                      scopes=sorted(c.scopes, key=lambda s: s.value), description=c.description)
            for c in self._checks
        ]

    def validate(
        self,
        subject: ValidationSubject,
        scopes: Optional[Iterable[CheckScope]] = None,
    ) -> ValidationReport:
        """Run every applicable check whose scope intersects `scopes` (default: all)."""
        return self.validate_context(ValidationContext(subject=subject, settings=self._settings), scopes)

    def validate_context(
        self,
        ctx: ValidationContext,
        scopes: Optional[Iterable[CheckScope]] = None,
    ) -> ValidationReport:
        """Same as `validate`, for a context whose facts (e.g. PDF metrics) are already known."""
        subject = ctx.subject
        selected = frozenset(scopes) if scopes is not None else ALL_SCOPES
        results: list[CheckResult] = []

        for check in self._checks:
            if not (check.scopes & selected) or not check.applies(ctx):
                continue
            try:
                findings = check.run(ctx)
            except Exception as exc:  # one broken check must not hide the others
                logger.exception("Check %s crashed", check.id)
                findings = [check.fail(f"Check could not run: {exc}", "Report this as a bug.")]
            results += [
                CheckResult(check_id=check.id, category=check.category, severity=self._severity(check),
                            **finding.model_dump())
                for finding in findings
            ]

        failures = [r for r in results if not r.passed]
        errors = sum(1 for r in failures if r.severity == "error")
        req = subject.requirements
        return ValidationReport(
            journal_id=req.profile_id,
            article_type=req.article_type,
            profile_version=req.profile_version,
            version_id=subject.version_id,
            scopes=sorted(selected, key=lambda s: s.value),
            passed=errors == 0,
            error_count=errors,
            warning_count=len(failures) - errors,
            results=results,
        )
