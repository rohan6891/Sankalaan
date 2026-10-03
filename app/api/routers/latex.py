"""
latex.py — Stateless formatting tools over HTTP
==================================================
POST /latex/render   Manuscript + journal → LaTeX source
POST /latex/compile  LaTeX source → PDF (application/pdf) or 422 + diagnostics
POST /latex/docx     LaTeX source → DOCX download

These power "edit the .tex in the browser → recompile / download" and are
reusable by any client. Session-aware versions arrive with Module 7.
"""

from typing import Optional

from fastapi import APIRouter, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.dependencies import CompilerDep, ConverterDep, JournalsDep, RendererDep
from app.documents import Manuscript
from app.formatting import RenderedDocument
from app.journals.models import TexEngine

router = APIRouter(prefix="/latex", tags=["LaTeX tools"])

_DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class RenderRequest(BaseModel):
    manuscript: Manuscript
    journal_id: Optional[str] = None
    article_type: Optional[str] = None


class SourceRequest(BaseModel):
    latex_source: str


class CompileRequest(SourceRequest):
    engine: Optional[TexEngine] = None  # default: the engine of the given (or default) journal
    journal_id: Optional[str] = None
    article_type: Optional[str] = None


@router.post("/render", response_model=RenderedDocument)
async def render(request: RenderRequest, journals: JournalsDep, renderer: RendererDep) -> RenderedDocument:
    requirements = journals.resolve(request.journal_id, request.article_type)
    return renderer.render(request.manuscript, requirements)


@router.post(
    "/compile",
    responses={200: {"content": {"application/pdf": {}}}, 422: {"description": "Compilation failed"}},
)
async def compile_source(request: CompileRequest, compiler: CompilerDep, journals: JournalsDep) -> Response:
    engine = request.engine or journals.resolve(request.journal_id, request.article_type).template.engine
    result = await compiler.compile(request.latex_source, engine)
    if result.success and result.pdf:
        return Response(content=result.pdf, media_type="application/pdf")
    return JSONResponse(
        status_code=422,
        content={"summary": result.summary, "diagnostics": result.diagnostics.model_dump()},
    )


@router.post("/docx", responses={200: {"content": {_DOCX_MEDIA_TYPE: {}}}})
async def convert_to_docx(request: SourceRequest, converter: ConverterDep) -> Response:
    docx = await converter.to_docx(request.latex_source)
    return Response(
        content=docx,
        media_type=_DOCX_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="paper.docx"'},
    )
