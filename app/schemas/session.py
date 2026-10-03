"""
session.py — Pydantic Schemas for Workspace Sessions
=======================================================
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class SessionCreate(BaseModel):
    """Request to create a new workspace session."""

    journal_id: Optional[str] = Field(
        default=None,
        description="Journal profile id (GET /api/journals); defaults to config journals.default_profile",
    )
    article_type: Optional[str] = Field(
        default=None,
        description="Article type of the journal; defaults to the journal's default type",
    )
    title: Optional[str] = Field(
        default=None,
        description="Optional working title for the document",
    )


class SessionResponse(BaseModel):
    """Response after creating or retrieving a session."""

    session_id: str
    journal_id: str
    article_type: str
    title: Optional[str] = None
    state: str = "initialized"
    created_at: datetime
    updated_at: datetime


class SessionState(BaseModel):
    """Full session state including formatting history."""

    session_id: str
    journal_id: str
    article_type: str
    title: Optional[str] = None
    state: str = "initialized"
    current_latex: Optional[str] = None
    current_pdf_key: Optional[str] = None
    formatting_plans: list[dict] = Field(default_factory=list)
    compilation_history: list[dict] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
