"""
remedies.py — From a failed rule to a question, from an answer to a fix
==========================================================================
Each remedy handles one validation check:

    questions(failures)  → what to ask the user (never guess missing facts)
    apply(question, answer) → the manuscript with the answer applied

Add one: subclass Remedy and list it in REMEDIES. Checks without a remedy
(e.g. page limits) are reported in the summary instead.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from app.agent import manuscript_edits as edits
from app.agent.assistant import ContentAssistant
from app.agent.questions import Question, QuestionOption
from app.documents import Manuscript
from app.documents.structuring.splitting import (
    split_affiliations,
    split_keywords,
    split_people,
    split_references,
)
from app.journals.models import JournalRequirements
from app.validation.models import CheckResult


@dataclass
class RemedyContext:
    manuscript: Manuscript
    requirements: JournalRequirements
    assistant: ContentAssistant


class Remedy(ABC):
    check_id: ClassVar[str]

    @abstractmethod
    def questions(self, failures: list[CheckResult], ctx: RemedyContext) -> list[Question]: ...

    @abstractmethod
    async def apply(self, question: Question, answer: str, ctx: RemedyContext) -> tuple[Manuscript, str]:
        """Return the updated manuscript and a one-line note of what changed."""

    def _id(self, *parts: str) -> str:
        return ":".join([self.check_id, *parts])


def _range(low, high, unit: str) -> str:
    if low is not None and high is not None:
        return f"{low}–{high} {unit}"
    if low is not None:
        return f"at least {low} {unit}"
    return f"at most {high} {unit}" if high is not None else unit


class TitleRemedy(Remedy):
    check_id = "front_matter.title"

    def questions(self, failures, ctx):
        if not any(f.code == "missing" for f in failures):
            return []
        return [Question(id=self._id("missing"), kind="text", prompt="What is the title of the paper?",
                         reason=failures[0].message)]

    async def apply(self, question, answer, ctx):
        return ctx.manuscript.model_copy(update={"title": answer}), "Added the title you provided."


class AuthorsRemedy(Remedy):
    check_id = "front_matter.authors"

    def questions(self, failures, ctx):
        asked = []
        for failure in failures:
            if failure.code == "missing_authors":
                asked.append(Question(id=self._id("authors"), kind="text", reason=failure.message,
                                      prompt="Who are the authors? (comma-separated)"))
            elif failure.code == "missing_affiliations":
                asked.append(Question(id=self._id("affiliations"), kind="text", reason=failure.message,
                                      prompt="What are the authors' affiliations? (separate several with ';')"))
            elif failure.code == "missing_country":
                asked.append(Question(
                    id=self._id("country", failure.actual or ""), kind="text", reason=failure.message,
                    prompt=f"Which country is “{failure.actual}” in?", placeholder="e.g. India",
                    context={"affiliation": failure.actual or ""}))
        return asked

    async def apply(self, question, answer, ctx):
        m = ctx.manuscript
        if question.id.endswith(":authors"):
            return m.model_copy(update={"authors": split_people(answer)}), "Added the authors."
        if question.id.endswith(":affiliations"):
            return m.model_copy(update={"affiliations": split_affiliations(answer)}), "Added the affiliations."
        old = question.context["affiliation"]
        return edits.replace_affiliation(m, old, f"{old}, {answer}"), f"Added the country '{answer}' to “{old}”."


class AbstractRemedy(Remedy):
    check_id = "front_matter.abstract"
    CONDENSE, KEEP = "condense", "keep"

    def questions(self, failures, ctx):
        rules = ctx.requirements.front_matter.abstract
        asked = []
        for failure in failures:
            if failure.code == "missing":
                asked.append(Question(id=self._id("missing"), kind="text", reason=failure.message,
                                      prompt="The journal requires an abstract. Please paste it."))
            elif failure.code == "too_long":
                asked.append(Question(
                    id=self._id("too_long"), kind="choice", reason=f"{failure.message} ({failure.actual}, limit {failure.expected})",
                    prompt=f"Your abstract has {failure.actual}; the journal allows {failure.expected}. What should I do?",
                    options=[QuestionOption(id=self.CONDENSE, label=f"Shorten it to {rules.max_words} words with AI (you can review it)"),
                             QuestionOption(id=self.KEEP, label="Keep my abstract as it is")],
                    recommended=self.CONDENSE))
            elif failure.code == "too_short":
                asked.append(Question(id=self._id("too_short"), kind="text", reason=failure.message,
                                      prompt=f"Your abstract has {failure.actual}; the journal expects {failure.expected}. "
                                             "Paste a longer version, or skip to keep it."))
        return asked

    async def apply(self, question, answer, ctx):
        m, rules = ctx.manuscript, ctx.requirements.front_matter.abstract
        if question.id.endswith(":too_long"):
            if answer != self.CONDENSE:
                return m, "Kept your abstract unchanged (over the word limit)."
            shorter = await ctx.assistant.condense(m.abstract, rules.max_words)
            return m.model_copy(update={"abstract": shorter}), f"Shortened the abstract to ≤ {rules.max_words} words (with your approval)."
        return m.model_copy(update={"abstract": answer}), "Used the abstract you provided."


class KeywordsRemedy(Remedy):
    check_id = "front_matter.keywords"

    def questions(self, failures, ctx):
        rules = ctx.requirements.front_matter.keywords
        failure = failures[0]
        return [Question(
            id=self._id(failure.code or "missing"), kind="text", reason=failure.message,
            prompt=f"Please provide {_range(rules.min_count, rules.max_count, 'items')} for '{rules.label}', separated by commas.",
            placeholder="e.g. predictive maintenance, deep learning, LSTM")]

    async def apply(self, question, answer, ctx):
        keywords = split_keywords(answer)
        return ctx.manuscript.model_copy(update={"keywords": keywords}), f"Set {len(keywords)} keywords."


class HighlightsRemedy(Remedy):
    check_id = "front_matter.highlights"
    HEADING = "Highlights"

    def questions(self, failures, ctx):
        rules = ctx.requirements.front_matter.highlights
        limit = f", each at most {rules.max_chars_each} characters" if rules.max_chars_each else ""
        return [Question(
            id=self._id("highlights"), kind="text", reason="; ".join(f.message for f in failures),
            prompt=f"The journal needs {_range(rules.min_count, rules.max_count, 'highlights')}{limit}. List them, one per line.")]

    async def apply(self, question, answer, ctx):
        items = [line.strip(" •-*") for line in answer.splitlines() if line.strip(" •-*")]
        return edits.put_section(ctx.manuscript, self.HEADING, "\n\n".join(items), "start"), f"Added {len(items)} highlights."


class SubjectClassificationRemedy(Remedy):
    check_id = "front_matter.subject_classification"

    def questions(self, failures, ctx):
        rules = ctx.requirements.front_matter.subject_classification
        return [Question(id=self._id("missing"), kind="text", reason=failures[0].message,
                         prompt=f"The journal requires {rules.scheme} classification. Please list your concepts.",
                         placeholder="e.g. Computing methodologies → Machine learning")]

    async def apply(self, question, answer, ctx):
        heading = ctx.requirements.front_matter.subject_classification.heading or "Subject Classification"
        return edits.put_section(ctx.manuscript, heading, answer, "start"), f"Added '{heading}'."


class MandatoryStatementsRemedy(Remedy):
    check_id = "statements.mandatory"

    def questions(self, failures, ctx):
        asked = []
        for failure in failures:
            heading = (failure.expected or failure.code or "").split(" / ")[0]
            asked.append(Question(
                id=self._id(failure.code or heading), kind="text", reason=failure.message,
                prompt=f"The journal requires a statement titled “{heading}”. What should it say?",
                placeholder="Not applicable.", context={"heading": heading}))
        return asked

    async def apply(self, question, answer, ctx):
        heading = question.context["heading"]
        return edits.put_section(ctx.manuscript, heading, answer, "end"), f"Added the '{heading}' statement."


class RequiredSectionsRemedy(Remedy):
    check_id = "structure.required_sections"

    def questions(self, failures, ctx):
        return [
            Question(id=self._id(f.expected or ""), kind="text", reason=f.message,
                     prompt=f"Your paper has no '{f.expected}' section, which the journal requires. "
                            "Paste its text to add it, or skip.",
                     context={"section": f.expected or ""})
            for f in failures if f.code == "missing_section"
        ]

    async def apply(self, question, answer, ctx):
        name = question.context["section"]
        if name == "References":
            return ctx.manuscript.model_copy(update={"references": split_references(answer)}), "Added the reference list."
        return edits.insert_required_section(ctx.manuscript, name, answer, ctx.requirements), f"Added the '{name}' section."


REMEDIES: dict[str, Remedy] = {
    remedy.check_id: remedy
    for remedy in (
        TitleRemedy(), AuthorsRemedy(), AbstractRemedy(), KeywordsRemedy(), HighlightsRemedy(),
        SubjectClassificationRemedy(), MandatoryStatementsRemedy(), RequiredSectionsRemedy(),
    )
}
