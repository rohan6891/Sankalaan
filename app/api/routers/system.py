"""
system.py — What this deployment can do (for the UI and for operators)
=========================================================================
GET /system   app + LLM info, accepted upload formats, and which journal
              document classes the compiler can actually build right now.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.dependencies import CompilerDep, DocumentsDep, JournalsDep, SettingsDep
from app.formatting import CompilerCapabilities

router = APIRouter(tags=["System"])


class LLMInfo(BaseModel):
    provider: str
    model: str


class SystemInfo(BaseModel):
    name: str
    version: str
    environment: str
    llm: LLMInfo
    upload_formats: list[str]
    journals: int
    compiler: CompilerCapabilities


@router.get("/system", response_model=SystemInfo)
async def system_info(
    settings: SettingsDep, journals: JournalsDep, documents: DocumentsDep, compiler: CompilerDep
) -> SystemInfo:
    return SystemInfo(
        name=settings.app.name,
        version=settings.app.version,
        environment=settings.app.environment,
        llm=LLMInfo(provider=settings.llm.provider, model=settings.llm_model()),
        upload_formats=documents.supported_extensions,
        journals=len(journals.list_journals()),
        compiler=await compiler.capabilities(journals.document_classes()),
    )
