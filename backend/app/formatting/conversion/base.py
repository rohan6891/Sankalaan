"""
base.py — Document conversion interface
==========================================
Converts the (possibly user-edited) LaTeX source, so a download always
reflects exactly what the user sees in the editor.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class DocumentConverter(ABC):
    @abstractmethod
    async def to_docx(self, latex_source: str) -> bytes:
        """LaTeX source → .docx bytes. Raises ConversionError on failure."""
