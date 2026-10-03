"""front_matter.py — Title, authors, abstract, keywords, highlights, classification."""

from __future__ import annotations

import re

from app.documents.affiliations import split_affiliation
from app.validation.checks.base import FormattingCheck, describe_range, within
from app.validation.models import CheckCategory, Finding
from app.validation.subject import ValidationContext

# one highlight per line / bullet / LaTeX \item (split BEFORE stripping markup, which joins lines)
_BULLETS = re.compile(r"\s*(?:\n|•|·|\\item\b|^\s*[-*]\s+)\s*", re.MULTILINE)
_LIST_ENV = re.compile(r"\\(?:begin|end)\{(?:itemize|enumerate|highlights)\}")


class TitleCheck(FormattingCheck):
    id = "front_matter.title"
    category = CheckCategory.FRONT_MATTER
    description = "A title is present and within the journal's length limit."

    def run(self, ctx: ValidationContext) -> list[Finding]:
        title = ctx.manuscript.title.strip()
        if not title:
            return [self.fail("The paper has no title.", "Add a title.", code="missing")]
        limit = ctx.requirements.front_matter.title_max_words
        words = len(ctx.words(title))
        if limit is not None and words > limit:
            return [self.fail("The title is too long.", "Shorten the title.", code="too_long",
                              expected=f"≤ {limit} words", actual=f"{words} words")]
        return [self.ok(f"Title present ({words} words).")]


class AuthorsCheck(FormattingCheck):
    id = "front_matter.authors"
    category = CheckCategory.FRONT_MATTER
    description = "Authors and affiliations are given (skipped for double-blind review)."

    def applies(self, ctx: ValidationContext) -> bool:
        return not ctx.requirements.submission.double_blind

    def run(self, ctx: ValidationContext) -> list[Finding]:
        fm, m = ctx.requirements.front_matter, ctx.manuscript
        findings = []
        if fm.require_authors and not m.authors:
            findings.append(self.fail("No authors are listed.", "Add the author names.", code="missing_authors"))
        if fm.require_affiliations and not m.affiliations:
            findings.append(self.fail("No affiliations are listed.", "Add each author's institution.", code="missing_affiliations"))
        if fm.require_affiliation_country:
            for affiliation in m.affiliations:
                if split_affiliation(affiliation).country is None:
                    findings.append(self.fail(
                        "The journal requires a country for every affiliation.",
                        "End the affiliation with its country, e.g. 'Institution, City, Country'.",
                        code="missing_country", actual=affiliation))
        return findings or [self.ok(f"{len(m.authors)} author(s), {len(m.affiliations)} affiliation(s).")]


class AbstractCheck(FormattingCheck):
    id = "front_matter.abstract"
    category = CheckCategory.FRONT_MATTER
    description = "The abstract is present, within the word limits and structured if required."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.front_matter.abstract.required

    def run(self, ctx: ValidationContext) -> list[Finding]:
        rules = ctx.requirements.front_matter.abstract
        abstract = ctx.manuscript.abstract
        if not abstract.strip():
            return [self.fail("The abstract is missing.", "Add an abstract.", code="missing")]
        findings = []
        words = len(ctx.words(abstract))
        if not within(words, rules.min_words, rules.max_words):
            findings.append(self.fail(
                "The abstract length is outside the journal's limits.",
                "Shorten the abstract." if rules.max_words and words > rules.max_words else "Expand the abstract.",
                code="too_long" if rules.max_words and words > rules.max_words else "too_short",
                expected=describe_range(rules.min_words, rules.max_words, "words"), actual=f"{words} words"))
        missing = [h for h in rules.structured_headings if h.casefold() not in abstract.casefold()]
        if rules.structured and missing:
            findings.append(self.fail(
                "The abstract must be structured.",
                f"Add the headings: {', '.join(missing)}.",
                code="unstructured",
                expected=", ".join(rules.structured_headings),
            ))
        return findings or [self.ok(f"Abstract present ({words} words).")]


class KeywordsCheck(FormattingCheck):
    id = "front_matter.keywords"
    category = CheckCategory.FRONT_MATTER
    description = "Keywords are present and within the journal's count limits."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.front_matter.keywords.required

    def run(self, ctx: ValidationContext) -> list[Finding]:
        rules = ctx.requirements.front_matter.keywords
        count = len(ctx.manuscript.keywords)
        limited = rules.min_count is not None or rules.max_count is not None
        expected = describe_range(rules.min_count, rules.max_count, "items") if limited else None
        if count == 0:
            return [self.fail(f"{rules.label} are missing.", f"Add {rules.label.lower()}.", code="missing", expected=expected)]
        if limited and not within(count, rules.min_count, rules.max_count):
            return [self.fail(f"Wrong number of {rules.label.lower()}.", "Adjust the keyword list.", code="count",
                              expected=expected, actual=str(count))]
        return [self.ok(f"{count} {rules.label.lower()}.")]


class HighlightsCheck(FormattingCheck):
    id = "front_matter.highlights"
    category = CheckCategory.FRONT_MATTER
    description = "Highlights are present: right number of bullets, each short enough."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.front_matter.highlights.required

    def run(self, ctx: ValidationContext) -> list[Finding]:
        rules = ctx.requirements.front_matter.highlights
        section = ctx.find_section(["Highlights", "Research Highlights"])
        if section is None:
            limit = f" of at most {rules.max_chars_each} characters each" if rules.max_chars_each else ""
            return [self.fail(
                "Highlights are missing.",
                f"Add a 'Highlights' section with "
                f"{describe_range(rules.min_count, rules.max_count, 'bullet points')}{limit}.",
                code="missing",
            )]
        items = [item for item in (ctx.plain(part).strip() for part in _BULLETS.split(_LIST_ENV.sub("", section.content))) if item]
        findings = []
        if not within(len(items), rules.min_count, rules.max_count):
            findings.append(self.fail("Wrong number of highlights.", "Adjust the highlight bullets.", code="count",
                                      expected=describe_range(rules.min_count, rules.max_count, "bullets"), actual=str(len(items))))
        if rules.max_chars_each:
            findings += [
                self.fail("A highlight is too long.", "Shorten it.", code="too_long", expected=f"≤ {rules.max_chars_each} characters",
                          actual=f"{len(item)} characters", location=item[:60])
                for item in items if len(item) > rules.max_chars_each
            ]
        return findings or [self.ok(f"{len(items)} highlights.")]


class SubjectClassificationCheck(FormattingCheck):
    id = "front_matter.subject_classification"
    category = CheckCategory.FRONT_MATTER
    description = "The required subject classification (e.g. ACM CCS concepts) is given."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.front_matter.subject_classification.required

    def run(self, ctx: ValidationContext) -> list[Finding]:
        rules = ctx.requirements.front_matter.subject_classification
        heading = rules.heading or rules.scheme or "Subject classification"
        if ctx.find_section([heading]) is not None or heading.casefold() in ctx.latex.casefold():
            return [self.ok(f"{heading} present.")]
        return [self.fail(f"{heading} are missing.", f"Add {rules.scheme} classification under '{heading}'.", code="missing",
                          expected=rules.scheme)]
