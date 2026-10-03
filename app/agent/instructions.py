"""
instructions.py — Turning the user's free-text instructions into settings
============================================================================
The LLM may only propose changes to a fixed allow-list of layout settings
(typed and validated here). Anything else ("rewrite my introduction") is
reported as out of scope — formatting never rewrites content on its own.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.journals.models import JournalRequirements
from app.llm import AbstractLLMProvider


def _parse_bool(raw: str) -> bool:
    value = raw.strip().casefold()
    if value in {"true", "yes", "on", "1", "enable", "enabled"}:
        return True
    if value in {"false", "no", "off", "0", "disable", "disabled"}:
        return False
    raise ValueError(f"'{raw}' is not yes/no")


def _parse_choice(*allowed: Any) -> Callable[[str], Any]:
    def parse(raw: str) -> Any:
        for option in allowed:
            if str(option).casefold() == raw.strip().casefold():
                return option
        raise ValueError(f"'{raw}' is not one of {', '.join(map(str, allowed))}")
    return parse


@dataclass(frozen=True)
class Setting:
    section: str  # JournalRequirements group, e.g. 'layout'
    field: str
    label: str
    parse: Callable[[str], Any]

    def current(self, requirements: JournalRequirements) -> Any:
        return getattr(getattr(requirements, self.section), self.field)

    def override(self, value: Any) -> dict[str, Any]:
        return {self.section: {self.field: value}}


SETTINGS: dict[str, Setting] = {
    "columns": Setting("layout", "columns", "number of columns", _parse_choice(1, 2)),
    "font_size_pt": Setting("layout", "font_size_pt", "body font size (pt)", lambda raw: int(float(raw))),
    "line_spacing": Setting("layout", "line_spacing", "line spacing", float),
    "paper": Setting("layout", "paper", "paper size", _parse_choice("a4", "letter")),
    "double_blind": Setting("submission", "double_blind", "anonymous (double-blind) submission", _parse_bool),
    "line_numbers": Setting("submission", "line_numbers", "line numbers", _parse_bool),
}

SettingName = Literal["columns", "font_size_pt", "line_spacing", "paper", "double_blind", "line_numbers"]


class RequestedChange(BaseModel):
    setting: SettingName
    value: str = Field(description="Requested value, e.g. '1', '11', 'a4', 'true'")
    quote: str = Field(default="", description="The part of the instruction that asked for it")


class InterpretedInstructions(BaseModel):
    changes: list[RequestedChange] = Field(default_factory=list)
    out_of_scope: list[str] = Field(
        default_factory=list, description="Requests that are not page-layout formatting"
    )


class InstructionInterpreter(ABC):
    @abstractmethod
    async def interpret(self, instructions: str, requirements: JournalRequirements) -> InterpretedInstructions:
        """Map free text to allowed setting changes."""


_SYSTEM = """You translate a researcher's formatting instructions into structured setting changes.

Allowed settings (use exactly these names): {settings}.
Only include a change when the user explicitly asks for it. Values must be plain: numbers ('1', '11', '1.5'),
'a4'/'letter', or 'true'/'false'.
Put every request that is NOT one of these settings (e.g. rewriting, adding content, changing citations)
into `out_of_scope`, phrased briefly. If nothing applies, return empty lists."""


class LLMInstructionInterpreter(InstructionInterpreter):
    def __init__(self, llm_provider: AbstractLLMProvider, max_chars: int) -> None:
        self._llm = llm_provider.get_chat_model().with_structured_output(InterpretedInstructions)
        self._max_chars = max_chars

    async def interpret(self, instructions: str, requirements: JournalRequirements) -> InterpretedInstructions:
        settings = ", ".join(f"{name} ({s.label}, currently {s.current(requirements)})" for name, s in SETTINGS.items())
        return await self._llm.ainvoke([
            SystemMessage(content=_SYSTEM.format(settings=settings)),
            HumanMessage(content=instructions[: self._max_chars]),
        ])
