"""
documents.py — Manuscript upload & structuring
=================================================
POST /documents/structure   multipart: `file` (pdf/docx/tex/md/txt) OR `text`
                            + optional `journal_id` / `article_type`
                            (the journal's section names help heading detection)
GET  /documents/formats     supported upload extensions
"""

from typing import Annotated, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.api.dependencies import DocumentsDep, JournalsDep
from app.documents import StructuredDocument

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.get("/formats", response_model=list[str])
async def supported_formats(documents: DocumentsDep) -> list[str]:
    return documents.supported_extensions


@router.post("/structure", response_model=StructuredDocument)
async def structure_document(
    documents: DocumentsDep,
    journals: JournalsDep,
    file: Annotated[Optional[UploadFile], File()] = None,
    text: Annotated[Optional[str], Form()] = None,
    journal_id: Annotated[Optional[str], Form()] = None,
    article_type: Annotated[Optional[str], Form()] = None,
) -> StructuredDocument:
    structure = journals.resolve(journal_id, article_type).structure
    if file is not None and file.filename:
        return await documents.process_file(file.filename, await file.read(), structure)
    if text and text.strip():
        return await documents.process_text(text, structure)
    raise HTTPException(status_code=422, detail="Provide either a file or text")
