"""sessions.py — Workspace session endpoints."""

from fastapi import APIRouter, HTTPException, status

from app.api.dependencies import DbDep, JournalsDep
from app.schemas.session import SessionCreate, SessionResponse, SessionState

router = APIRouter(prefix="/sessions", tags=["Sessions"])


@router.post("", response_model=SessionResponse)
async def create_session(
    request: SessionCreate,
    db: DbDep,
    journals: JournalsDep,
) -> SessionResponse:
    """Create a session bound to a journal (validated against the catalog)."""
    requirements = journals.resolve(request.journal_id, request.article_type)
    return await db.create_session(
        journal_id=requirements.profile_id,
        article_type=requirements.article_type,
        title=request.title,
    )


@router.get("/{session_id}", response_model=SessionState)
async def get_session(session_id: str, db: DbDep) -> SessionState:
    session = await db.get_session(session_id)
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return session
