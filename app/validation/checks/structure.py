"""structure.py — Are the required sections present, in the expected order?"""

from __future__ import annotations

from typing import Optional

from app.validation.checks.base import FormattingCheck
from app.validation.models import CheckCategory, CheckScope, Finding
from app.validation.subject import ValidationContext

_REFERENCES = "References"


def _position(ctx: ValidationContext, canonical: str) -> Optional[int]:
    """Index of the first section matching `canonical` (incl. aliases)."""
    structure = ctx.requirements.structure
    return next(
        (i for i, s in enumerate(ctx.manuscript.sections) if structure.matches(canonical, s.heading)),
        None,
    )


def _present(ctx: ValidationContext, canonical: str) -> bool:
    if canonical == _REFERENCES and ctx.manuscript.references:
        return True  # the reference list is its own part, not a body section
    return _position(ctx, canonical) is not None


class RequiredSectionsCheck(FormattingCheck):
    id = "structure.required_sections"
    category = CheckCategory.STRUCTURE
    scopes = frozenset({CheckScope.TEXT, CheckScope.LAYOUT})
    description = "Every section the journal requires is present (synonyms accepted)."

    def run(self, ctx: ValidationContext) -> list[Finding]:
        structure = ctx.requirements.structure
        missing = [name for name in structure.required_sections if not _present(ctx, name)]
        if not missing:
            return [self.ok(f"All {len(structure.required_sections)} required sections are present.")]
        return [
            self.fail(
                f"Required section '{name}' is missing.",
                f"Add a '{name}' section"
                + (f" (also accepted: {', '.join(structure.section_aliases[name][:3])})."
                   if structure.section_aliases.get(name) else "."),
                code="missing_section",
                expected=name,
            )
            for name in missing
        ]


class SectionOrderCheck(FormattingCheck):
    id = "structure.section_order"
    category = CheckCategory.STRUCTURE
    severity = "warning"
    description = "Required sections appear in the journal's order."

    def applies(self, ctx: ValidationContext) -> bool:
        return ctx.requirements.structure.enforce_order

    def run(self, ctx: ValidationContext) -> list[Finding]:
        found = [
            (name, position)
            for name in ctx.requirements.structure.required_sections
            if name != _REFERENCES and (position := _position(ctx, name)) is not None
        ]
        out_of_order = [
            (previous[0], current[0])
            for previous, current in zip(found, found[1:])
            if current[1] < previous[1]
        ]
        if not out_of_order:
            return [self.ok("Required sections are in the expected order.")]
        return [
            self.fail(f"'{after}' appears before '{before}'.", f"Move '{after}' after '{before}'.",
                      expected=" → ".join(name for name, _ in found))
            for before, after in out_of_order
        ]
