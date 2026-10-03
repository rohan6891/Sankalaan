"""
formatting_agent.py — Core Formatting Agent Service
=======================================================
This service orchestrates the formatting pipeline:
1. Receives raw text + journal guidelines
2. Uses the abstracted LLM provider to generate a FormattingPlan
3. Streams progress callbacks for real-time WebSocket updates
4. Returns the structured plan for the compiler engine

The agent NEVER writes LaTeX directly — it only produces
structured FormattingPlan objects via with_structured_output().

The LLM provider is injected via AbstractLLMProvider, so
switching from Groq to OpenAI to Gemini is transparent.
"""

from __future__ import annotations

import logging
from typing import AsyncGenerator, Callable, Optional

from langchain_core.messages import HumanMessage, SystemMessage

from app.llm import AbstractLLMProvider
from app.agent.prompts import FORMATTING_SYSTEM_PROMPT, build_user_prompt
from app.journals.models import JournalRequirements
from app.schemas.formatting import FormattingPlan

logger = logging.getLogger(__name__)


# Type alias for the progress callback
ProgressCallback = Callable[[str, str], None]
# (event_type, message) → e.g., ("thinking", "Analyzing journal constraints...")


class FormattingAgentService:
    """
    The Formatting Agent — responsible for analyzing manuscript
    text against journal guidelines and producing a structured
    FormattingPlan.

    This class depends ONLY on AbstractLLMProvider, never on any
    concrete LLM implementation. The provider is injected at
    construction time.
    """

    def __init__(self, llm_provider: AbstractLLMProvider) -> None:
        """
        Initialize with an abstracted LLM provider.

        Args:
            llm_provider: Any implementation of AbstractLLMProvider.
                         The agent doesn't care which model is behind it.
        """
        self._provider = llm_provider
        self._llm = llm_provider.get_chat_model()

    @property
    def provider_info(self) -> str:
        """Human-readable description of the active LLM provider."""
        return self._provider.describe()

    async def generate_formatting_plan(
        self,
        requirements: JournalRequirements,
        raw_text: str,
        user_instructions: str = "",
        on_progress: Optional[ProgressCallback] = None,
    ) -> FormattingPlan:
        """
        Generate a structured formatting plan from raw text.

        This is the main entry point for the formatting pipeline.
        The LLM is asked to produce a FormattingPlan using
        with_structured_output() — guaranteeing type-safe output.

        Args:
            requirements: Resolved journal requirements (app/journals).
            raw_text: The user's raw manuscript text.
            user_instructions: Optional NL instructions from the user.
            on_progress: Optional callback for streaming status updates.

        Returns:
            A fully structured FormattingPlan.
        """

        def _emit(event_type: str, message: str) -> None:
            if on_progress:
                on_progress(event_type, message)
            logger.info("[%s] %s", event_type, message)

        _emit("thinking", f"Using {self.provider_info}")
        _emit(
            "thinking",
            f"Analyzing manuscript against {requirements.name} ({requirements.article_type_label}) requirements...",
        )

        # Build the prompt from resolved requirements + raw text
        user_prompt = build_user_prompt(
            requirements=requirements,
            raw_text=raw_text,
            user_instructions=user_instructions,
        )

        # Create the structured output chain
        # with_structured_output() forces the LLM to return a
        # FormattingPlan object — no freeform text parsing needed
        structured_llm = self._llm.with_structured_output(FormattingPlan)

        _emit("generating", "Generating formatting plan...")

        messages = [
            SystemMessage(content=FORMATTING_SYSTEM_PROMPT),
            HumanMessage(content=user_prompt),
        ]

        try:
            plan: FormattingPlan = await structured_llm.ainvoke(messages)
        except Exception as e:
            _emit("error", f"LLM call failed: {str(e)}")
            raise

        # Log the generated plan summary
        _emit(
            "complete",
            f"Plan generated: {len(plan.sections)} sections, "
            f"{len(plan.required_packages)} packages, "
            f"{len(plan.constraint_warnings)} warnings",
        )

        if plan.constraint_warnings:
            for warning in plan.constraint_warnings:
                _emit("warning", f"⚠ {warning}")

        return plan

    async def generate_plan_streaming(
        self,
        requirements: JournalRequirements,
        raw_text: str,
        user_instructions: str = "",
    ) -> AsyncGenerator[tuple[str, str], None]:
        """
        Generator version that yields (event_type, message) tuples
        for real-time WebSocket streaming.

        Usage:
            async for event_type, message in agent.generate_plan_streaming(...):
                await websocket.send_json({"type": event_type, "message": message})
        """
        events: list[tuple[str, str]] = []

        def _collect(event_type: str, message: str) -> None:
            events.append((event_type, message))

        # Yield initial status
        yield ("thinking", f"Initializing {self.provider_info}...")
        yield (
            "thinking",
            f"Loading {requirements.name} formatting requirements...",
        )

        try:
            plan = await self.generate_formatting_plan(
                requirements=requirements,
                raw_text=raw_text,
                user_instructions=user_instructions,
                on_progress=_collect,
            )

            # Yield collected progress events
            for event in events:
                yield event

            # Yield the final plan as a serialized event
            yield ("plan_ready", plan.model_dump_json())

        except Exception as e:
            yield ("error", f"Agent failed: {str(e)}")
