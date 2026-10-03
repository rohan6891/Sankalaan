"""
validation.py — Formatting validation endpoints
==================================================
GET  /validation/checks     every registered check (id, category, severity, scopes)
POST /validation/validate   manuscript (+ optional edited LaTeX) → compile → ValidationReport

Pass `latex_source` to validate a hand-edited document; otherwise the
manuscript is rendered with the journal's template first.
"""

from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.dependencies import CompilerDep, JournalsDep, RendererDep, ValidatorDep
from app.documents import Manuscript
from app.validation import CheckScope, ValidationReport, ValidationSubject
from app.validation.models import CheckInfo

router = APIRouter(prefix="/validation", tags=["Validation"])


class ValidateRequest(BaseModel):
    manuscript: Manuscript
    journal_id: Optional[str] = None
    article_type: Optional[str] = None
    overrides: dict[str, Any] = Field(default_factory=dict)
    latex_source: Optional[str] = None
    scopes: Optional[list[CheckScope]] = Field(default=None, description="Default: all scopes")


@router.get("/checks", response_model=list[CheckInfo])
async def list_checks(validator: ValidatorDep) -> list[CheckInfo]:
    return validator.describe()


@router.post("/validate", response_model=ValidationReport)
async def validate(
    request: ValidateRequest,
    journals: JournalsDep,
    renderer: RendererDep,
    compiler: CompilerDep,
    validator: ValidatorDep,
) -> ValidationReport:
    requirements = journals.resolve(request.journal_id, request.article_type, request.overrides)
    source = request.latex_source or renderer.render(request.manuscript, requirements).source
    result = await compiler.compile(source, requirements.template.engine)
    return validator.validate(ValidationSubject(request.manuscript, requirements, source, result), request.scopes)
