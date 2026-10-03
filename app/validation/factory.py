"""factory.py — Build the formatting validator from configuration."""

from __future__ import annotations

from app.config import Settings
from app.validation.checks import default_checks
from app.validation.validator import FormattingValidator


def build_validator(settings: Settings) -> FormattingValidator:
    return FormattingValidator(default_checks(), settings.validation)
