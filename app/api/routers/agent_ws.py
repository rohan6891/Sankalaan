"""
agent_ws.py — Live Formatting Agent runs over a WebSocket
============================================================
Client → {"command": "run", "instructions"?, "journal_id"?, "article_type"?}
         {"command": "answer", "answers": {question_id: answer | null}}
Server → WorkspaceEvent JSON: {"type": status|warning|questions|version|done|error, "message", "data"}
"""

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.api.dependencies import WorkspaceDep
from app.documents.errors import DocumentError
from app.formatting.errors import FormattingError
from app.journals.errors import JournalError
from app.services.errors import SessionNotFoundError, WorkspaceError

logger = logging.getLogger(__name__)
router = APIRouter(tags=["WebSockets"])

# Errors the user can act on — reported to the client, the socket stays open
_USER_ERRORS = (WorkspaceError, JournalError, DocumentError, FormattingError, ValidationError)


@router.websocket("/agent/{session_id}")
async def agent_websocket(websocket: WebSocket, session_id: str, workspace: WorkspaceDep) -> None:
    await websocket.accept()
    try:
        await workspace.sessions.get(session_id)
    except SessionNotFoundError:
        await websocket.send_json({"type": "error", "message": "Session not found", "data": {}})
        await websocket.close()
        return

    try:
        while True:
            data = await websocket.receive_json()
            command = data.get("command")
            try:
                if command == "run":
                    events = workspace.runs.start(session_id, data.get("instructions", ""),
                                                  data.get("journal_id"), data.get("article_type"))
                elif command == "answer":
                    events = workspace.runs.answer(session_id, data.get("answers") or {})
                else:
                    await websocket.send_json({"type": "error", "message": f"Unknown command '{command}'", "data": {}})
                    continue
                async for event in events:
                    await websocket.send_json(event.model_dump(mode="json"))
            except _USER_ERRORS as exc:
                await websocket.send_json({"type": "error", "message": str(exc), "data": {}})
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for session %s", session_id)
