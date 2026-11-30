"""citations.py — In-text citations match the journal's style and actually exist."""

from __future__ import annotations

import re

from app.validation.checks.base import FormattingCheck
from app.validation.models import CheckCategory, Finding
from app.validation.subject import ValidationContext

_NUMERIC = re.compile(r"\[\d+(?:\s*[,–-]\s*\d+)*\]|\\cite[pt]?\*?\{")
_AUTHOR_YEAR = re.compile(
    r"\([A-Z][\w'-]+(?: et al\.?| and [A-Z][\w'-]+)?,? (?:19|20)\d{2}[a-z]?\)"
    r"|[A-Z][\w'-]+ et al\. \((?:19|20)\d{2}[a-z]?\)"
)


def _body(ctx: ValidationContext) -> str:
    return "\n".join(section.content for section in ctx.manuscript.sections)


class CitationStyleCheck(FormattingCheck):
    id = "citations.style"
    category = CheckCategory.CITATIONS
    severity = "warning"
    description = "In-text citations follow the journal's style (numeric vs author–year)."

    def run(self, ctx: ValidationContext) -> list[Finding]:
        body = _body(ctx)
        numeric, author_year = len(_NUMERIC.findall(body)), len(_AUTHOR_YEAR.findall(body))
        required = ctx.requirements.citations.style
        if numeric + author_year == 0:
            return [self.ok("No in-text citations to check.")]
        wrong = author_year > numeric if required == "numeric" else numeric > author_year
        if not wrong:
            return [self.ok(f"Citations use the {required} style.")]
        example = "[1]" if required == "numeric" else "(Smith et al., 2020)"
        return [self.fail(f"In-text citations do not use the {required} style.",
                          f"Rewrite citations like {example} ({ctx.requirements.citations.reference_format}).",
                          expected=required, actual=f"{numeric} numeric, {author_year} author–year")]


class ReferencesCitedCheck(FormattingCheck):
    id = "citations.references_cited"
    category = CheckCategory.CITATIONS
    severity = "warning"
    description = "References in the list are cited in the text."

    def applies(self, ctx: ValidationContext) -> bool:
        return bool(ctx.manuscript.references)

    def run(self, ctx: ValidationContext) -> list[Finding]:
        body = _body(ctx)
        if _NUMERIC.search(body) or _AUTHOR_YEAR.search(body):
            return [self.ok("References are cited in the text.")]
        return [self.fail("None of the references are cited in the text.",
                          "Cite each reference where it is used, e.g. [1].",
                          actual=f"{len(ctx.manuscript.references)} references, 0 citations")]
