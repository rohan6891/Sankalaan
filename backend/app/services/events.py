"""events.py — What the workspace streams to clients during a run."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

WorkspaceEventType = Literal["status", "warning", "questions", "version", "done", "error"]


class WorkspaceEvent(BaseModel):
    type: WorkspaceEventType
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
