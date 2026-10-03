"""
base.py — The check interface
================================
A check is a small, deterministic rule. To add one: subclass
FormattingCheck, set its metadata, implement `run`, and list it in
checks/__init__.py. Nothing else changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar, Optional

from app.validation.models import CheckCategory, CheckScope, Finding, Severity
from app.validation.subject import ValidationContext


class FormattingCheck(ABC):
    id: ClassVar[str]
    category: ClassVar[CheckCategory]
    description: ClassVar[str]
    severity: ClassVar[Severity] = "error"
    scopes: ClassVar[frozenset[CheckScope]] = frozenset({CheckScope.TEXT, CheckScope.LAYOUT})

    def applies(self, ctx: ValidationContext) -> bool:
        """Whether the journal's rules make this check relevant at all."""
        return True

    @abstractmethod
    def run(self, ctx: ValidationContext) -> list[Finding]:
        """Return at least one finding (a pass or the failures)."""

    # ── helpers for readable checks ───────────────────────────

    @staticmethod
    def ok(message: str, **details: Optional[str]) -> Finding:
        return Finding(passed=True, message=message, **details)

    @staticmethod
    def fail(message: str, fix_hint: str, **details: Optional[str]) -> Finding:
        return Finding(passed=False, message=message, fix_hint=fix_hint, **details)


def within(value: int, low: Optional[int], high: Optional[int]) -> bool:
    return (low is None or value >= low) and (high is None or value <= high)


def describe_range(low: Optional[int], high: Optional[int], unit: str) -> str:
    if low is not None and high is not None:
        return f"{low}–{high} {unit}"
    return f"≥ {low} {unit}" if low is not None else f"≤ {high} {unit}"
