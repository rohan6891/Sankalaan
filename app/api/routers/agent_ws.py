"""
agent_ws.py — WebSocket Endpoint for Live Agent Streaming
======================================================
Allows the frontend to connect via WebSocket and receive
real-time status updates as the LLM agent "thinks" and
the compiler builds the document.
"""

import json
import logging
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.api.dependencies import AgentDep, CompilerDep, DbDep, JournalsDep
from app.journals.errors import JournalError
from app.schemas.formatting import FormattingPlan

logger = logging.getLogger(__name__)
router = APIRouter(tags=["WebSockets"])


@router.websocket("/agent/{session_id}")
async def agent_websocket(
    websocket: WebSocket,
    session_id: str,
    db: DbDep,
    agent: AgentDep,
    compiler: CompilerDep,
    journals: JournalsDep,
) -> None:
    """
    WebSocket endpoint for real-time agent execution.
    Expects JSON messages from the client to trigger processing.
    """
    await websocket.accept()

    # Verify session exists
    session = await db.get_session(session_id)
    if not session:
        await websocket.send_json({"type": "error", "message": "Session not found"})
        await websocket.close()
        return

    try:
        while True:
            # Wait for client to trigger the pipeline
            data: dict[str, Any] = await websocket.receive_json()
            command = data.get("command")

            if command == "format":
                raw_text = data.get("raw_text", "")
                instructions = data.get("instructions", "")
                try:
                    requirements = journals.resolve(
                        data.get("journal_id") or session.journal_id,
                        data.get("article_type") or session.article_type,
                    )
                except JournalError as exc:
                    await websocket.send_json({"type": "error", "message": str(exc)})
                    continue
                await db.update_session_state(session_id, "planning")

                # 1. Run Agent Streaming
                plan_dict = None
                async for event_type, message in agent.generate_plan_streaming(
                    requirements=requirements,
                    raw_text=raw_text,
                    user_instructions=instructions,
                ):
                    if event_type == "plan_ready":
                        plan_dict = json.loads(message)
                        # We don't send the full plan text to the log stream,
                        # just acknowledge it's ready.
                        await websocket.send_json(
                            {"type": "complete", "message": "Formatting plan finalized"}
                        )
                    else:
                        await websocket.send_json(
                            {"type": event_type, "message": message}
                        )

                if not plan_dict:
                    await websocket.send_json(
                        {"type": "error", "message": "Failed to generate plan"}
                    )
                    continue

                plan = FormattingPlan(**plan_dict)
                await db.save_formatting_plan(session_id, plan)

                # 2. Run Compilation
                await websocket.send_json(
                    {"type": "compiling", "message": "Generating LaTeX source..."}
                )
                await db.update_session_state(session_id, "compiling")

                latex_source, result = await compiler.compile_from_plan(
                    plan=plan,
                    raw_text=raw_text,
                    session_id=session_id,
                )

                await db.add_compilation_version(session_id, result)

                if result.success:
                    await websocket.send_json(
                        {
                            "type": "compiling",
                            "message": f"Compilation successful! (PDF key: {result.pdf_key})",
                        }
                    )
                    await db.update_session_state(
                        session_id,
                        state="completed",
                        current_latex=latex_source,
                        current_pdf_key=result.pdf_key,
                    )
                    
                    # Send final payload back to client
                    await websocket.send_json(
                        {
                            "type": "result",
                            "payload": {
                                "success": True,
                                "latex_source": latex_source,
                                "pdf_key": result.pdf_key,
                                "compilation_log": result.log_output,
                            },
                        }
                    )
                else:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": f"LaTeX Compilation failed: {result.error_summary}",
                        }
                    )
                    await db.update_session_state(
                        session_id,
                        state="error",
                        current_latex=latex_source,
                    )
                    await websocket.send_json(
                        {
                            "type": "result",
                            "payload": {
                                "success": False,
                                "latex_source": latex_source,
                                "error_summary": result.error_summary,
                                "compilation_log": result.log_output,
                            },
                        }
                    )

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for session {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {str(e)}", exc_info=True)
        try:
            await websocket.send_json({"type": "error", "message": str(e)})
        except Exception:
            pass
