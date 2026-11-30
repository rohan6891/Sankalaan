"""limits.py — Pages, words, references, figures and tables within the journal's limits."""

from __future__ import annotations

import re

from app.validation.checks.base import FormattingCheck
from app.validation.models import CheckCategory, Finding
from app.validation.subject import ValidationContext


class PageLimitCheck(FormattingCheck):
    id = "limits.pages"
    category = CheckCategory.LIMITS
    description = "The compiled paper is within the page limit."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.limits.max_pages is not None and ctx.pdf is not None

    def run(self, ctx: ValidationContext) -> list[Finding]:
        limit, pages = ctx.requirements.limits.max_pages, ctx.pdf.page_count
        if pages <= limit:
            return [self.ok(f"{pages} of {limit} pages.")]
        return [self.fail("The paper exceeds the page limit.",
                          f"Shorten the paper by {pages - limit} page(s) or move material to an appendix.",
                          expected=f"≤ {limit} pages", actual=f"{pages} pages")]


class WordLimitCheck(FormattingCheck):
    id = "limits.words"
    category = CheckCategory.LIMITS
    description = "The main text is within the word limit."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.limits.max_words is not None

    def run(self, ctx: ValidationContext) -> list[Finding]:
        limit = ctx.requirements.limits.max_words
        words = sum(len(ctx.words(s.content)) for s in ctx.manuscript.sections)
        if words <= limit:
            return [self.ok(f"{words} of {limit} words.")]
        return [self.fail("The main text exceeds the word limit.", f"Remove about {words - limit} words.",
                          expected=f"≤ {limit} words", actual=f"{words} words")]


class ReferenceLimitCheck(FormattingCheck):
    id = "limits.references"
    category = CheckCategory.LIMITS
    description = "The reference list is within the limit."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.limits.max_references is not None

    def run(self, ctx: ValidationContext) -> list[Finding]:
        limit, count = ctx.requirements.limits.max_references, len(ctx.manuscript.references)
        if count <= limit:
            return [self.ok(f"{count} of {limit} references.")]
        return [self.fail("Too many references.", f"Remove {count - limit} reference(s).",
                          expected=f"≤ {limit}", actual=str(count))]


class FloatLimitCheck(FormattingCheck):
    id = "limits.figures_tables"
    category = CheckCategory.LIMITS
    description = "The number of figures and tables is within the limits."

    def applies(self, ctx: ValidationContext) -> bool:
        limits = ctx.requirements.limits
        return limits.max_figures is not None or limits.max_tables is not None

    def run(self, ctx: ValidationContext) -> list[Finding]:
        limits, findings = ctx.requirements.limits, []
        for kind, limit in (("figure", limits.max_figures), ("table", limits.max_tables)):
            count = len(re.findall(rf"\\begin\{{{kind}\*?\}}", ctx.latex))
            if limit is not None and count > limit:
                findings.append(self.fail(f"Too many {kind}s.", f"Remove or merge {count - limit} {kind}(s).",
                                          expected=f"≤ {limit}", actual=str(count)))
        return findings or [self.ok("Figures and tables are within the limits.")]
