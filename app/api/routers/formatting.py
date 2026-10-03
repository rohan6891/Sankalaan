"""
formatting.py — Paper upload and Formatting Agent runs (REST)
================================================================
POST /sessions/{id}/document   multipart `file` OR `text` → V1 (original) + structure report
POST /sessions/{id}/runs       start the agent      → all events of the run
POST /sessions/{id}/answers    answer its questions → all events until done / next questions

The WebSocket (agent_ws.py) streams the same events live; these REST
variants collect them and return them at once.
"""

from typing import Annotated, Any, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.api.dependencies import WorkspaceDep
from app.db.models import DocumentVersion
from app.documents import StructuredDocument
from app.services.events import WorkspaceEvent

router = APIRouter(prefix="/sessions/{session_id}", tags=["Formatting"])


class DocumentUploaded(BaseModel):
    version: DocumentVersion
    structure: StructuredDocument


class RunRequest(BaseModel):
    instructions: str = ""
    journal_id: Optional[str] = None
    article_type: Optional[str] = None


class AnswerRequest(BaseModel):
    answers: dict[str, Optional[str]] = Field(description="question id → answer text or option id (null = skip)")


@router.post("/document", response_model=DocumentUploaded)
async def upload_document(
    session_id: str,
    workspace: WorkspaceDep,
    file: Annotated[Optional[UploadFile], File()] = None,
    text: Annotated[Optional[str], Form()] = None,
) -> DocumentUploaded:
    if file is not None and file.filename:
        version, structure = await workspace.intake.add_file(session_id, file.filename, await file.read())
    elif text and text.strip():
        version, structure = await workspace.intake.add_text(session_id, text)
    else:
        raise HTTPException(status_code=422, detail="Provide either a file or text")
    return DocumentUploaded(version=version, structure=structure)


async def _collect(events: Any) -> list[WorkspaceEvent]:
    return [event async for event in events]


@router.post("/runs", response_model=list[WorkspaceEvent])
async def start_run(session_id: str, request: RunRequest, workspace: WorkspaceDep) -> list[WorkspaceEvent]:
    return await _collect(workspace.runs.start(session_id, request.instructions, request.journal_id, request.article_type))


@router.post("/answers", response_model=list[WorkspaceEvent])
async def answer(session_id: str, request: AnswerRequest, workspace: WorkspaceDep) -> list[WorkspaceEvent]:
    return await _collect(workspace.runs.answer(session_id, request.answers))
