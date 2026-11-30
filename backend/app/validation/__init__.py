"""
Formatting validation — deterministic checks of a compiled document
against the resolved journal requirements.

    FormattingValidator   validate(subject, scopes?) → ValidationReport
    ValidationSubject     manuscript + requirements + LaTeX + compile result
"""

from app.validation.checks import default_checks
from app.validation.models import CheckScope, ValidationReport
from app.validation.subject import ValidationSubject
from app.validation.validator import FormattingValidator

__all__ = ["CheckScope", "FormattingValidator", "ValidationReport", "ValidationSubject", "default_checks"]
