"""
errors.py — Domain exception → HTTP response mapping
=======================================================
Domain code raises meaningful exceptions; only this module knows how
they translate to HTTP status codes. To map a new domain error, add its
base class to `_DOMAIN_ERRORS` and its status to `_STATUS_CODES`.

Every domain error response has the same shape:
    {"detail": "<human readable>", "error": "<machine code, e.g. session_not_found>"}
"""

import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.documents.errors import (
    DocumentError,
    DocumentTooLargeError,
    ExtractionError,
    UnsupportedFormatError,
)
from app.formatting.errors import (
    CompilerUnavailableError,
    ConversionError,
    FormattingError,
    TemplateNotFoundError,
)
from app.services.errors import (
    ArtifactNotFoundError,
    NoDocumentError,
    NotAwaitingInputError,
    RunInProgressError,
    SessionNotFoundError,
    VersionNotFoundError,
    WorkspaceError,
)
from app.journals.errors import (
    ArticleTypeNotFoundError,
    InvalidRequirementsError,
    JournalError,
    JournalNotFoundError,
)

_DOMAIN_ERRORS: tuple[type[Exception], ...] = (JournalError, DocumentError, FormattingError, WorkspaceError)

_STATUS_CODES: dict[type[Exception], int] = {
    JournalNotFoundError: 404,
    ArticleTypeNotFoundError: 404,
    InvalidRequirementsError: 422,
    UnsupportedFormatError: 415,
    DocumentTooLargeError: 413,
    ExtractionError: 422,
    TemplateNotFoundError: 500,
    CompilerUnavailableError: 503,
    ConversionError: 502,
    SessionNotFoundError: 404,
    VersionNotFoundError: 404,
    ArtifactNotFoundError: 404,
    NoDocumentError: 409,
    NotAwaitingInputError: 409,
    RunInProgressError: 409,
}


def error_code(exc: Exception) -> str:
    """'SessionNotFoundError' → 'session_not_found'."""
    name = type(exc).__name__.removesuffix("Error")
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def register_exception_handlers(app: FastAPI) -> None:
    async def handle_domain_error(_: Request, exc: Exception) -> JSONResponse:
        status = next((code for cls, code in _STATUS_CODES.items() if isinstance(exc, cls)), 500)
        return JSONResponse(status_code=status, content={"detail": str(exc), "error": error_code(exc)})

    for error_type in _DOMAIN_ERRORS:
        app.add_exception_handler(error_type, handle_domain_error)
