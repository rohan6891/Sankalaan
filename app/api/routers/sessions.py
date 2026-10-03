"""
sessions.py — Workspace sessions (the chats in the sidebar)
==============================================================
POST   /sessions                       create (title?, journal_id?, article_type?)
GET    /sessions                       list, most recent first
GET    /sessions/{id}                  one session
PATCH  /sessions/{id}                  rename and/or switch journal
DELETE /sessions/{id}
GET    /sessions/{id}/messages         the conversation
GET    /sessions/{id}/questions        what the agent is waiting for (if anything)
"""

from typing import Optional

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.agent import Question
from app.api.dependencies import WorkspaceDep
from app.db.models import ChatMessage, Session

router = APIRouter(prefix="/sessions", tags=["Sessions"])


class CreateSession(BaseModel):
    title: Optional[str] = None
    journal_id: Optional[str] = None
    article_type: Optional[str] = None


class UpdateSession(BaseModel):
    title: Optional[str] = None
    journal_id: Optional[str] = None
    article_type: Optional[str] = None


@router.post("", response_model=Session, status_code=status.HTTP_201_CREATED)
async def create_session(request: CreateSession, workspace: WorkspaceDep) -> Session:
    return await workspace.sessions.create(request.title, request.journal_id, request.article_type)


@router.get("", response_model=list[Session])
async def list_sessions(workspace: WorkspaceDep) -> list[Session]:
    return await workspace.sessions.list()


@router.get("/{session_id}", response_model=Session)
async def get_session(session_id: str, workspace: WorkspaceDep) -> Session:
    return await workspace.sessions.get(session_id)


@router.patch("/{session_id}", response_model=Session)
async def update_session(session_id: str, request: UpdateSession, workspace: WorkspaceDep) -> Session:
    session = await workspace.sessions.get(session_id)
    if request.journal_id:
        session = await workspace.sessions.select_journal(session_id, request.journal_id, request.article_type)
    if request.title:
        session = await workspace.sessions.rename(session_id, request.title)
    return session


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: str, workspace: WorkspaceDep) -> Response:
    await workspace.sessions.delete(session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{session_id}/messages", response_model=list[ChatMessage])
async def list_messages(session_id: str, workspace: WorkspaceDep) -> list[ChatMessage]:
    return await workspace.sessions.messages(session_id)


@router.get("/{session_id}/questions", response_model=list[Question])
async def pending_questions(session_id: str, workspace: WorkspaceDep) -> list[Question]:
    return await workspace.runs.pending_questions(session_id)
