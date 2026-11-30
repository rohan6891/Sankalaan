"""
factory.py — Build the Formatting Agent and its checkpointer from configuration
==================================================================================
The checkpointer keeps paused runs (waiting for the user's answers):
'memory' for development, 'postgres' to survive restarts. It owns a
connection, so it is entered into the caller's AsyncExitStack.
"""

from __future__ import annotations

from contextlib import AsyncExitStack
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from app.agent.assistant import LLMContentAssistant
from app.agent.graph import AgentDependencies, FormattingAgent
from app.agent.instructions import LLMInstructionInterpreter
from app.config import Settings
from app.formatting import DocumentRenderer, LatexCompiler
from app.journals import JournalCatalog
from app.llm import AbstractLLMProvider
from app.validation import FormattingValidator


async def build_checkpointer(settings: Settings, stack: AsyncExitStack) -> Any:
    if settings.agent.checkpointer == "memory":
        return InMemorySaver()
    if not settings.database_url:
        raise ValueError("agent.checkpointer is 'postgres' but DATABASE_URL is not set in backend/.env.")
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    saver = await stack.enter_async_context(
        AsyncPostgresSaver.from_conn_string(settings.database_url.get_secret_value())
    )
    await saver.setup()  # creates the checkpoint tables once
    return saver


def build_formatting_agent(
    settings: Settings,
    checkpointer: Any,
    llm_provider: AbstractLLMProvider,
    journals: JournalCatalog,
    renderer: DocumentRenderer,
    compiler: LatexCompiler,
    validator: FormattingValidator,
) -> FormattingAgent:
    return FormattingAgent(
        AgentDependencies(
            journals=journals,
            renderer=renderer,
            compiler=compiler,
            validator=validator,
            interpreter=LLMInstructionInterpreter(llm_provider, settings.agent.instruction_max_chars,
                                                  settings.agent.max_content_edits),
            assistant=LLMContentAssistant(llm_provider),
            max_fix_rounds=settings.agent.max_fix_rounds,
            max_content_edits=settings.agent.max_content_edits,
            content_context_chars=settings.agent.content_context_chars,
        ),
        checkpointer,
    )
