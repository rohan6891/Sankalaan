"""
agent_ws.py — WebSocket endpoint for live formatting runs
============================================================
Client → {"command": "format", "raw_text": ..., "journal_id"?, "article_type"?, "instructions"?}
Server → {"type": "status"|"warning"|"error"|"result", "message": ..., "payload"?: FormattingOutcome}
"""

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.api.dependencies import DbDep, PipelineDep
from app.documents.errors import DocumentError
from app.formatting.errors import FormattingError
from app.journals.errors import JournalError
from app.services.formatting_pipeline import FormatRequest

logger = logging.getLogger(__name__)
router = APIRouter(tags=["WebSockets"])

# Errors the user can act on — reported to the client, the socket stays open
_USER_ERRORS = (JournalError, DocumentError, FormattingError, ValidationError)


@router.websocket("/agent/{session_id}")
async def agent_websocket(websocket: WebSocket, session_id: str, db: DbDep, pipeline: PipelineDep) -> None:
    await websocket.accept()
    if await db.get_session(session_id) is None:
        await websocket.send_json({"type": "error", "message": "Session not found"})
        await websocket.close()
        return

    try:
        while True:
            data = await websocket.receive_json()
            if data.get("command") != "format":
                await websocket.send_json({"type": "error", "message": "Unknown command"})
                continue
            try:
                request = FormatRequest(
                    session_id=session_id,
                    raw_text=data.get("raw_text", ""),
                    journal_id=data.get("journal_id"),
                    article_type=data.get("article_type"),
                    instructions=data.get("instructions", ""),
                )
                async for event in pipeline.run(request):
                    message = {"type": event.type, "message": event.message}
                    if event.outcome is not None:
                        message["payload"] = event.outcome.model_dump(mode="json")
                    await websocket.send_json(message)
            except _USER_ERRORS as exc:
                await websocket.send_json({"type": "error", "message": str(exc)})
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for session %s", session_id)
    except Exception as exc:
        logger.exception("WebSocket error for session %s", session_id)
        try:
            await websocket.send_json({"type": "error", "message": str(exc)})
        except Exception:
            pass
