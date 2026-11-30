"""events.py — What a running agent reports to its caller (streamed)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

EventType = Literal["status", "warning", "questions", "done"]


class AgentEvent(BaseModel):
    type: EventType
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
