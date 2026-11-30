"""
escaping.py — Plain text → safe LaTeX
========================================
Plain-text content (from txt/md/docx/pdf uploads) is escaped so special
characters print literally. LaTeX content (from .tex uploads) is trusted
markup and passed through untouched.
"""

from __future__ import annotations

import re

from app.documents.models import ContentFormat

_SPECIALS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
_SPECIALS_RE = re.compile("|".join(re.escape(c) for c in _SPECIALS))


def escape_text(text: str) -> str:
    """Escape LaTeX special characters (single pass, so escapes are never re-escaped)."""
    return _SPECIALS_RE.sub(lambda match: _SPECIALS[match.group(0)], text)


def inline(text: str, content_format: ContentFormat = "plain") -> str:
    """A short single-line value (title, name, heading, keyword)."""
    text = " ".join(text.split())
    return text if content_format == "latex" else escape_text(text)


def body(text: str, content_format: ContentFormat = "plain") -> str:
    """
    Multi-paragraph body text. Blank lines separate paragraphs; single line
    breaks inside a paragraph are joined with spaces (wrapped text).
    """
    if content_format == "latex":
        return text.strip()
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    return "\n\n".join(escape_text(" ".join(p.split())) for p in paragraphs)
