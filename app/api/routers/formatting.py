"""
formatting.py — Run the formatting pipeline synchronously
============================================================
Same run as the WebSocket endpoint (agent_ws.py), but returns only the
final outcome. Prefer the WebSocket for live progress.
"""

from fastapi import APIRouter, HTTPException

from app.api.dependencies import PipelineDep
from app.services.formatting_pipeline import FormatRequest, FormattingOutcome, SessionNotFoundError

router = APIRouter(tags=["Formatting"])


@router.post("/format", response_model=FormattingOutcome)
async def format_document(request: FormatRequest, pipeline: PipelineDep) -> FormattingOutcome:
    outcome = None
    try:
        async for event in pipeline.run(request):
            outcome = event.outcome or outcome
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Session not found") from exc
    if outcome is None:
        raise HTTPException(status_code=500, detail="Formatting run produced no result")
    return outcome
