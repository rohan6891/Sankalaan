"""
content.py — Formatting must never lose the author's words
=============================================================
Compares the words of the manuscript with the words in the compiled PDF.
Headings are excluded (classes restyle them: small caps, numbering).
"""

from __future__ import annotations

import re
from collections import Counter

from app.validation.checks.base import FormattingCheck
from app.validation.models import CheckCategory, CheckScope, Finding
from app.validation.subject import ValidationContext

_TOKEN = re.compile(r"[0-9a-z]+")
_SAMPLE = 8


def _tokens(text: str) -> Counter:
    return Counter(_TOKEN.findall(text.casefold()))


class ContentPreservedCheck(FormattingCheck):
    id = "content.preserved"
    category = CheckCategory.CONTENT
    scopes = frozenset({CheckScope.TEXT, CheckScope.LAYOUT})
    description = "Every word of the manuscript appears in the compiled PDF."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.pdf is not None

    def run(self, ctx: ValidationContext) -> list[Finding]:
        m = ctx.manuscript
        parts = [m.title, m.abstract, m.preamble, *m.keywords, *m.references, *(s.content for s in m.sections)]
        if not ctx.requirements.submission.double_blind:
            parts += [*m.authors, *m.affiliations]
        expected = _tokens(" ".join(ctx.plain(p) for p in parts))
        total = sum(expected.values())
        if total == 0:
            return [self.ok("No manuscript text to compare.")]

        found = _tokens(ctx.pdf.text)
        missing = expected - found
        # A word absent as a token may be glued to a superscript label in extraction
        # ('Doe'+'a' → 'doea'). Only fully absent words get this benefit, so a dropped
        # paragraph whose words occur elsewhere is still detected by the count deficit.
        stream = "".join(_TOKEN.findall(ctx.pdf.text.casefold()))
        missing = Counter({
            word: n for word, n in missing.items() if found[word] > 0 or word not in stream
        })
        coverage = 1 - sum(missing.values()) / total
        threshold = ctx.settings.min_content_coverage
        if coverage >= threshold:
            return [self.ok(f"{coverage:.1%} of the manuscript's words are in the PDF.")]
        sample = ", ".join(word for word, _ in missing.most_common(_SAMPLE))
        return [self.fail(
            "Text from the manuscript is missing in the compiled PDF.",
            "Check that no section, paragraph or reference was dropped by the template.",
            expected=f"≥ {threshold:.0%} of words", actual=f"{coverage:.1%} (missing e.g.: {sample})")]
