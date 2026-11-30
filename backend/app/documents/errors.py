"""errors.py — Document processing errors (mapped to HTTP codes by the API)."""


class DocumentError(Exception):
    """Base class for document processing errors."""


class UnsupportedFormatError(DocumentError):
    def __init__(self, filename: str, supported: list[str]) -> None:
        super().__init__(
            f"Unsupported file type for '{filename}'. Supported: {', '.join(supported)}"
        )


class DocumentTooLargeError(DocumentError):
    def __init__(self, size_bytes: int, limit_bytes: int) -> None:
        super().__init__(
            f"File is {size_bytes / 1_048_576:.1f} MB; the limit is {limit_bytes / 1_048_576:.0f} MB"
        )


class ExtractionError(DocumentError):
    """The file could not be read (corrupt, encrypted, empty, ...)."""
