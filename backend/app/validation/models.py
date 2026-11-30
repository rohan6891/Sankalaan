"""
models.py — Validation contracts
===================================
A ValidationReport is tied to WHAT was checked (journal profile + version
and, from Module 6, the document version id). A PASS is only valid for
that exact combination (architecture §13).
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field

Severity = Literal["error", "warning"]


class CheckCategory(str, Enum):
    BUILD = "build"
    LAYOUT = "layout"
    STRUCTURE = "structure"
    FRONT_MATTER = "front_matter"
    LIMITS = "limits"
    CITATIONS = "citations"
    STATEMENTS = "statements"
    CONTENT = "content"


class CheckScope(str, Enum):
    """What kind of change can invalidate a check (used by impact analysis)."""

    TEXT = "text"      # wording changed (humanisation, revision)
    LAYOUT = "layout"  # template / journal / class changed


class Finding(BaseModel):
    """One observation made by a check."""

    passed: bool
    message: str
    code: Optional[str] = None  # machine-readable reason, e.g. 'too_long', 'missing_country'
    expected: Optional[str] = None
    actual: Optional[str] = None
    location: Optional[str] = None
    fix_hint: Optional[str] = None


class CheckResult(Finding):
    """A finding stamped with the check that produced it."""

    check_id: str
    category: CheckCategory
    severity: Severity


class CheckInfo(BaseModel):
    """Describes a registered check (for UIs and docs)."""

    id: str
    category: CheckCategory
    severity: Severity
    scopes: list[CheckScope]
    description: str


class ValidationReport(BaseModel):
    journal_id: str
    article_type: str
    profile_version: str
    version_id: Optional[str] = Field(default=None, description="Document version that was checked")
    scopes: list[CheckScope]
    passed: bool = Field(description="True when no error-severity check failed")
    error_count: int
    warning_count: int
    results: list[CheckResult]
    checked_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def failures(self) -> list[CheckResult]:
        return [r for r in self.results if not r.passed]
