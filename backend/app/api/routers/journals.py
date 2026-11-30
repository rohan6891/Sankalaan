"""
journals.py — Journal Catalog Endpoints (powers the journal selector)
========================================================================
GET  /journals                               → selectable journals
GET  /journals/{journal_id}                  → one journal + its article types
GET  /journals/{journal_id}/requirements     → resolved rules (?article_type=)
POST /journals/{journal_id}/requirements     → resolved rules + user overrides
"""

from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.dependencies import JournalsDep
from app.journals import JournalRequirements, JournalSummary

router = APIRouter(prefix="/journals", tags=["Journals"])


class ResolveRequirementsRequest(BaseModel):
    article_type: Optional[str] = None
    overrides: dict[str, Any] = Field(
        default_factory=dict,
        description="Partial rules layered on top (same shape as JournalRequirements), "
        "e.g. {'layout': {'columns': 1}}",
    )


@router.get("", response_model=list[JournalSummary])
async def list_journals(journals: JournalsDep) -> list[JournalSummary]:
    return journals.list_journals()


@router.get("/{journal_id}", response_model=JournalSummary)
async def get_journal(journal_id: str, journals: JournalsDep) -> JournalSummary:
    return journals.get_summary(journal_id)


@router.get("/{journal_id}/requirements", response_model=JournalRequirements)
async def get_requirements(
    journal_id: str,
    journals: JournalsDep,
    article_type: Optional[str] = None,
) -> JournalRequirements:
    return journals.resolve(journal_id, article_type)


@router.post("/{journal_id}/requirements", response_model=JournalRequirements)
async def resolve_requirements(
    journal_id: str,
    request: ResolveRequirementsRequest,
    journals: JournalsDep,
) -> JournalRequirements:
    return journals.resolve(journal_id, request.article_type, request.overrides)
