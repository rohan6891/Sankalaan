"""
log_parser.py — LaTeX log → LatexDiagnostics
===============================================
Understands the `-file-line-error` format ('./paper.tex:12: message'),
classic '! message' errors and the standard LaTeX warnings.
"""

from __future__ import annotations

import re

from app.formatting.compilation.models import LatexDiagnostics, LatexMessage

_FILE_LINE_ERROR = re.compile(r"^(?:\./)?[^:\n]+\.tex:(\d+):\s*(.+)$", re.MULTILINE)
_BANG_ERROR = re.compile(r"^!\s*(.+)$", re.MULTILINE)
_MISSING_FILE = re.compile(r"File [`'](.+?)' not found")
_UNDEFINED_CITATION = re.compile(r"Citation [`'](.+?)' (?:on page \d+ )?undefined")
_UNDEFINED_REFERENCE = re.compile(r"Reference [`'](.+?)' on page \d+ undefined")
_OVERFULL = re.compile(r"^Overfull \\[hv]box", re.MULTILINE)
_LATEX_WARNING = re.compile(r"^(?:LaTeX|Package \w+|Class \w+) Warning: (.+?)(?:\n\n|\.$)", re.MULTILINE | re.DOTALL)
_PAGES = re.compile(r"Output written on .+? \((\d+) pages?")


def _unique(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


_PASS_MARKER = re.compile(r"^=== Pass \d+ ===$", re.MULTILINE)


def final_pass(log: str) -> str:
    """
    Compilers run LaTeX several times; citations and cross-references only
    resolve on later passes, so only the LAST pass describes the output.
    """
    passes = [chunk for chunk in _PASS_MARKER.split(log) if chunk.strip()]
    return passes[-1] if passes else log


def parse_latex_log(log: str) -> LatexDiagnostics:
    log = final_pass(log)
    errors: list[LatexMessage] = []
    seen: set[str] = set()
    for match in _FILE_LINE_ERROR.finditer(log):
        message = match.group(2).strip()
        if message not in seen:
            seen.add(message)
            errors.append(LatexMessage(message=message, line=int(match.group(1))))
    for match in _BANG_ERROR.finditer(log):
        message = match.group(1).strip()
        if message not in seen and not message.startswith("==>"):
            seen.add(message)
            errors.append(LatexMessage(message=message))

    pages = _PAGES.findall(log)
    return LatexDiagnostics(
        errors=errors,
        missing_files=_unique(_MISSING_FILE.findall(log)),
        undefined_citations=_unique(_UNDEFINED_CITATION.findall(log)),
        undefined_references=_unique(_UNDEFINED_REFERENCE.findall(log)),
        overfull_boxes=len(_OVERFULL.findall(log)),
        warnings=_unique(" ".join(w.split()) for w in _LATEX_WARNING.findall(log)),
        page_count=int(pages[-1]) if pages else None,
    )
