"""layout.py — Does the output use the journal's template and page layout?"""

from __future__ import annotations

import re

from app.validation.checks.base import FormattingCheck
from app.validation.models import CheckCategory, CheckScope, Finding
from app.validation.subject import ValidationContext

_DOCUMENTCLASS = re.compile(r"\\documentclass\s*(?:\[([^\]]*)\])?\s*\{([^}]*)\}")
_PAPER_SIZES_PT = {"a4": (595.3, 841.9), "letter": (612.0, 792.0)}
_LAYOUT_ONLY = frozenset({CheckScope.LAYOUT})


def _declared_class(latex: str) -> tuple[str, list[str]]:
    match = _DOCUMENTCLASS.search(latex)
    if not match:
        return "", []
    options = [o.strip() for o in (match.group(1) or "").split(",") if o.strip()]
    return match.group(2).strip(), options


class DocumentClassCheck(FormattingCheck):
    id = "layout.document_class"
    category = CheckCategory.LAYOUT
    scopes = _LAYOUT_ONLY
    description = "The journal's document class and class options are used."

    def run(self, ctx: ValidationContext) -> list[Finding]:
        template = ctx.requirements.template
        declared, options = _declared_class(ctx.latex)
        findings = []
        if declared != template.document_class:
            findings.append(self.fail(
                "Wrong document class.", f"Use \\documentclass{{{template.document_class}}}.",
                expected=template.document_class, actual=declared or "none"))
        missing = [o for o in template.class_options if o not in options]
        if missing:
            findings.append(self.fail(
                "Required class options are missing.", f"Add [{', '.join(missing)}] to \\documentclass.",
                expected=", ".join(template.class_options), actual=", ".join(options) or "none"))
        return findings or [self.ok(f"Uses {declared} [{', '.join(options)}].")]


class PaperSizeCheck(FormattingCheck):
    id = "layout.paper_size"
    category = CheckCategory.LAYOUT
    severity = "warning"
    scopes = _LAYOUT_ONLY
    description = "The page size matches the journal (when the template sets it)."

    def applies(self, ctx: ValidationContext) -> bool:
        # classes such as IEEEtran/acmart own their page geometry
        return ctx.requirements.layout.margins is not None and ctx.pdf is not None

    def run(self, ctx: ValidationContext) -> list[Finding]:
        paper = ctx.requirements.layout.paper
        width, height = _PAPER_SIZES_PT[paper]
        tolerance = ctx.settings.paper_size_tolerance_pt
        actual = f"{ctx.pdf.page_width_pt:.0f}×{ctx.pdf.page_height_pt:.0f} pt"
        if abs(ctx.pdf.page_width_pt - width) <= tolerance and abs(ctx.pdf.page_height_pt - height) <= tolerance:
            return [self.ok(f"Page size is {paper} ({actual}).")]
        return [self.fail(f"Page size is not {paper}.", f"Use {paper}paper.",
                          expected=f"{width:.0f}×{height:.0f} pt", actual=actual)]


class ColumnsCheck(FormattingCheck):
    id = "layout.columns"
    category = CheckCategory.LAYOUT
    scopes = _LAYOUT_ONLY
    description = "Body text uses the required number of columns."

    def applies(self, ctx: ValidationContext) -> bool:
        # very short documents give no reliable column evidence
        return ctx.pdf is not None and ctx.pdf.measured_blocks >= ctx.settings.columns_min_blocks

    def run(self, ctx: ValidationContext) -> list[Finding]:
        required = ctx.requirements.layout.columns
        detected = 2 if ctx.pdf.narrow_block_ratio >= ctx.settings.two_column_min_narrow_ratio else 1
        if detected == required:
            return [self.ok(f"{detected}-column layout.")]
        return [self.fail("Column layout does not match the journal.",
                          f"Use the journal's {required}-column template.",
                          expected=f"{required} column(s)", actual=f"{detected} column(s)")]


class BodyFontSizeCheck(FormattingCheck):
    id = "layout.font_size"
    category = CheckCategory.LAYOUT
    scopes = _LAYOUT_ONLY
    description = "Body text is set in the journal's font size."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.pdf is not None and ctx.pdf.body_font_size > 0

    def run(self, ctx: ValidationContext) -> list[Finding]:
        required = ctx.requirements.layout.font_size_pt
        actual = ctx.pdf.body_font_size
        if abs(actual - required) <= ctx.settings.font_size_tolerance_pt:
            return [self.ok(f"Body text is {actual:g} pt.")]
        return [self.fail("Body font size does not match the journal.",
                          f"Use {required} pt body text (class option or template).",
                          expected=f"{required} pt", actual=f"{actual:g} pt")]


class LineNumbersCheck(FormattingCheck):
    id = "layout.line_numbers"
    category = CheckCategory.LAYOUT
    scopes = _LAYOUT_ONLY
    description = "Line numbers are enabled when the journal requires them for submission."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.submission.line_numbers

    def run(self, ctx: ValidationContext) -> list[Finding]:
        if "\\linenumbers" in ctx.latex:
            return [self.ok("Line numbers are enabled.")]
        return [self.fail("Line numbers are required for submission.",
                          "Add \\usepackage{lineno} and \\linenumbers.")]


class AnonymityCheck(FormattingCheck):
    id = "layout.anonymous"
    category = CheckCategory.LAYOUT
    description = "Author names do not appear in a double-blind submission."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.submission.double_blind and ctx.pdf is not None

    def run(self, ctx: ValidationContext) -> list[Finding]:
        text = ctx.pdf.text.casefold()
        exposed = [name for name in ctx.manuscript.authors if name.casefold() in text]
        if not exposed:
            return [self.ok("No author names appear in the PDF.")]
        return [self.fail(f"Author name '{name}' is visible.", "Remove identifying information for double-blind review.")
                for name in exposed]
