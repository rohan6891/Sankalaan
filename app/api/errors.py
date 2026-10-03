"""
errors.py — Domain exception → HTTP response mapping
=======================================================
Domain code raises meaningful exceptions; only this module knows how
they translate to HTTP status codes.
"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.journals.errors import (
    ArticleTypeNotFoundError,
    InvalidRequirementsError,
    JournalError,
    JournalNotFoundError,
)

_STATUS_CODES: dict[type[Exception], int] = {
    JournalNotFoundError: 404,
    ArticleTypeNotFoundError: 404,
    InvalidRequirementsError: 422,
}


def register_exception_handlers(app: FastAPI) -> None:
    async def handle_journal_error(_: Request, exc: JournalError) -> JSONResponse:
        status = next(
            (code for cls, code in _STATUS_CODES.items() if isinstance(exc, cls)), 500
        )
        return JSONResponse(status_code=status, content={"detail": str(exc)})

    app.add_exception_handler(JournalError, handle_journal_error)
