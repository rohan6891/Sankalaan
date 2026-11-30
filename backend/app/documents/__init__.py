"""
Document processing — extract text from uploads and structure it into a
Manuscript without ever rewriting the author's content.

Downstream code should only need:
    DocumentProcessor     (file/text → StructuredDocument)
    Manuscript            (the structured content contract)
"""

from app.documents.models import Manuscript, Section, StructuredDocument
from app.documents.processor import DocumentProcessor

__all__ = ["DocumentProcessor", "Manuscript", "Section", "StructuredDocument"]
