"""errors.py — Journal requirement errors (mapped to HTTP codes by the API)."""


class JournalError(Exception):
    """Base class for journal requirement errors."""


class JournalNotFoundError(JournalError):
    def __init__(self, profile_id: str) -> None:
        super().__init__(f"Journal profile '{profile_id}' not found")
        self.profile_id = profile_id


class ArticleTypeNotFoundError(JournalError):
    def __init__(self, profile_id: str, article_type: str, available: list[str]) -> None:
        super().__init__(
            f"Article type '{article_type}' is not defined for '{profile_id}'. "
            f"Available: {', '.join(available) or 'none'}"
        )
        self.profile_id = profile_id
        self.article_type = article_type


class InvalidRequirementsError(JournalError):
    """Merged layers (or user overrides) do not form valid requirements."""


class ProfileConfigurationError(JournalError):
    """A profile file is malformed (bad YAML, duplicate id, cycle, ...)."""
