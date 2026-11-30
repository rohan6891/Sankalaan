"""
versions.py — A session's document versions
==============================================
GET  /sessions/{id}/versions                         V1 original → formatted / edited
POST /sessions/{id}/versions                         recompile edited LaTeX → new EDITED version
GET  /sessions/{id}/versions/{vid}                   one version
GET  /sessions/{id}/versions/{vid}/files/{name}      pdf | tex | source | manuscript | report
                                                     (?download=true → attachment, else inline)
GET  /sessions/{id}/versions/{vid}/docx              DOCX converted from the version's LaTeX
GET  /sessions/{id}/versions/{vid}/report            validation report of exactly this version
GET  /sessions/{id}/versions/{vid}/manuscript        structured content of this version

Every file is reached through its session and version — clients can never
address raw storage buckets or keys.
"""

from typing import Literal, Optional
from urllib.parse import quote

from fastapi import APIRouter, Response, status
from pydantic import BaseModel

from app.api.dependencies import WorkspaceDep
from app.db.models import DocumentVersion
from app.documents import Manuscript
from app.formatting import LatexDiagnostics
from app.services.versions import FileContent
from app.validation import ValidationReport

router = APIRouter(prefix="/sessions/{session_id}/versions", tags=["Versions"])

FileName = Literal["pdf", "tex", "source", "manuscript", "report"]


class RecompileRequest(BaseModel):
    latex_source: str
    base_version_id: Optional[str] = None  # default: the latest version


class RecompileResponse(BaseModel):
    version: DocumentVersion
    compiled: bool
    summary: str
    diagnostics: LatexDiagnostics
    report: ValidationReport


def _file_response(content: FileContent, download: bool) -> Response:
    disposition = "attachment" if download else "inline"
    return Response(
        content=content.data,
        media_type=content.media_type,
        headers={"Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(content.filename)}"},
    )


@router.get("", response_model=list[DocumentVersion])
async def list_versions(session_id: str, workspace: WorkspaceDep) -> list[DocumentVersion]:
    return await workspace.versions.list(session_id)


@router.post("", response_model=RecompileResponse, status_code=status.HTTP_201_CREATED)
async def recompile(session_id: str, request: RecompileRequest, workspace: WorkspaceDep) -> RecompileResponse:
    result = await workspace.versions.recompile(session_id, request.latex_source, request.base_version_id)
    return RecompileResponse(
        version=result.version,
        compiled=result.compile.success,
        summary=result.compile.summary,
        diagnostics=result.compile.diagnostics,
        report=result.report,
    )


@router.get("/{version_id}", response_model=DocumentVersion)
async def get_version(session_id: str, version_id: str, workspace: WorkspaceDep) -> DocumentVersion:
    return await workspace.versions.get(session_id, version_id)


@router.get("/{version_id}/files/{name}", responses={200: {"description": "The file"}})
async def get_file(session_id: str, version_id: str, name: FileName, workspace: WorkspaceDep,
                   download: bool = False) -> Response:
    return _file_response(await workspace.versions.file(session_id, version_id, name), download)


@router.get("/{version_id}/docx", responses={200: {"description": "DOCX download"}})
async def get_docx(session_id: str, version_id: str, workspace: WorkspaceDep) -> Response:
    return _file_response(await workspace.versions.docx(session_id, version_id), download=True)


@router.get("/{version_id}/report", response_model=ValidationReport)
async def get_report(session_id: str, version_id: str, workspace: WorkspaceDep) -> ValidationReport:
    return await workspace.versions.report(session_id, version_id)


@router.get("/{version_id}/manuscript", response_model=Manuscript)
async def get_manuscript(session_id: str, version_id: str, workspace: WorkspaceDep) -> Manuscript:
    return await workspace.versions.manuscript(session_id, version_id)
