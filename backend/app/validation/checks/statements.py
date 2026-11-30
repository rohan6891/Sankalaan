"""statements.py — Mandatory declarations (funding, competing interests, ...) are present."""

from __future__ import annotations

from app.validation.checks.base import FormattingCheck
from app.validation.models import CheckCategory, Finding
from app.validation.subject import ValidationContext


class MandatoryStatementsCheck(FormattingCheck):
    id = "statements.mandatory"
    category = CheckCategory.STATEMENTS
    description = "Every declaration the journal requires has its own heading."

    def applies(self, ctx: ValidationContext) -> bool:
        return bool(ctx.requirements.mandatory_statements)

    def run(self, ctx: ValidationContext) -> list[Finding]:
        headings = ctx.requirements.structure.statement_headings
        findings = []
        for statement in ctx.requirements.mandatory_statements:
            accepted = headings.get(statement, [statement.replace("_", " ").title()])
            if ctx.find_section(accepted) is None:
                findings.append(self.fail(
                    f"Missing statement: {accepted[0]}.",
                    f"Add a section titled '{accepted[0]}' (write 'Not applicable' if it does not apply).",
                    code=statement, expected=" / ".join(accepted)))
        return findings or [self.ok(f"All {len(ctx.requirements.mandatory_statements)} mandatory statements present.")]
