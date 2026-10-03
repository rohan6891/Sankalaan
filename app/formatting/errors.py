"""errors.py — Formatting tool errors (mapped to HTTP codes by the API)."""


class FormattingError(Exception):
    """Base class for formatting tool errors."""


class TemplateNotFoundError(FormattingError):
    def __init__(self, template: str, profile_id: str) -> None:
        super().__init__(f"Template '{template}' (used by journal '{profile_id}') does not exist")


class CompilerUnavailableError(FormattingError):
    """The LaTeX engine / compiler service cannot be reached or is not installed."""


class ConversionError(FormattingError):
    """Converting the document to another format (e.g. DOCX) failed."""
