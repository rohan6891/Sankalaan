"""
formatting.py — Synchronous formatting pipeline endpoint
===========================================================
Agent planning → LaTeX generation → compilation. The streaming
equivalent lives in agent_ws.py. (Both move onto one application
service in Module 6.)
"""

import logging

from fastapi import APIRouter, HTTPException

from app.api.dependencies import AgentDep, CompilerDep, DbDep, JournalsDep
from app.schemas.formatting import FormattingRequest, FormattingResponse

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Formatting"])


@router.post("/format", response_model=FormattingResponse)
async def format_document(
    request: FormattingRequest,
    db: DbDep,
    agent: AgentDep,
    compiler: CompilerDep,
    journals: JournalsDep,
) -> FormattingResponse:
    session = await db.get_session(request.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Journal errors (unknown id / article type) surface as 404/422 here
    requirements = journals.resolve(
        request.journal_id or session.journal_id,
        request.article_type or session.article_type,
    )
    await db.update_session_state(request.session_id, "planning")

    try:
        plan = await agent.generate_formatting_plan(
            requirements=requirements,
            raw_text=request.raw_text,
            user_instructions=request.user_instructions,
        )
        await db.save_formatting_plan(request.session_id, plan)

        await db.update_session_state(request.session_id, "compiling")
        latex_source, result = await compiler.compile_from_plan(
            plan=plan,
            raw_text=request.raw_text,
            session_id=request.session_id,
        )
        await db.add_compilation_version(request.session_id, result)

        await db.update_session_state(
            request.session_id,
            state="completed" if result.success else "error",
            current_latex=latex_source,
            current_pdf_key=result.pdf_key,
        )
        return FormattingResponse(
            session_id=request.session_id,
            plan=plan,
            compilation=result,
            latex_source=latex_source,
        )
    except Exception as exc:
        logger.exception("Formatting pipeline failed for session %s", request.session_id)
        await db.update_session_state(request.session_id, "error")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
