"""build.py — Does the document compile cleanly?"""

from __future__ import annotations

from app.validation.checks.base import FormattingCheck
from app.validation.models import CheckCategory, Finding
from app.validation.subject import ValidationContext


class CompilesCheck(FormattingCheck):
    id = "build.compiles"
    category = CheckCategory.BUILD
    description = "The LaTeX source compiles to a PDF without errors."

    def run(self, ctx: ValidationContext) -> list[Finding]:
        result = ctx.subject.compile_result
        if result.success:
            return [self.ok("Compiled without errors.")]
        diagnostics = result.diagnostics
        findings = [
            self.fail(error.message, "Fix the LaTeX error at this line.",
                      location=f"line {error.line}" if error.line else None)
            for error in diagnostics.errors[:5]
        ]
        return findings or [self.fail(result.summary, "Check the compilation log.")]


class MissingFilesCheck(FormattingCheck):
    id = "build.missing_files"
    category = CheckCategory.BUILD
    description = "Every class, package and file the document needs is installed."

    def run(self, ctx: ValidationContext) -> list[Finding]:
        missing = ctx.subject.compile_result.diagnostics.missing_files
        if not missing:
            return [self.ok("All required LaTeX files are available.")]
        return [
            self.fail(f"Missing LaTeX file '{name}'.",
                      "Install it in the compiler (see latex-compiler/texmf/README.md).", actual=name)
            for name in missing
        ]


class UnresolvedReferencesCheck(FormattingCheck):
    id = "build.unresolved_references"
    category = CheckCategory.BUILD
    severity = "warning"
    description = "All \\cite and \\ref targets resolve."

    def run(self, ctx: ValidationContext) -> list[Finding]:
        d = ctx.subject.compile_result.diagnostics
        unresolved = [f"citation '{c}'" for c in d.undefined_citations] + [f"reference '{r}'" for r in d.undefined_references]
        if not unresolved:
            return [self.ok("All citations and cross-references resolve.")]
        return [self.fail(f"Undefined {item}.", "Add the missing reference entry or label.") for item in unresolved]


class OverfullBoxesCheck(FormattingCheck):
    id = "build.overfull_boxes"
    category = CheckCategory.BUILD
    severity = "warning"
    description = "Text does not overflow into the margins."

    def run(self, ctx: ValidationContext) -> list[Finding]:
        count = ctx.subject.compile_result.diagnostics.overfull_boxes
        limit = ctx.settings.max_overfull_boxes
        if count <= limit:
            return [self.ok(f"{count} overfull boxes (limit {limit}).")]
        return [self.fail(f"{count} lines overflow into the margin.",
                          "Rephrase or break long words/URLs/equations in the affected paragraphs.",
                          expected=f"≤ {limit}", actual=str(count))]
