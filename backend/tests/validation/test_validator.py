"""The validator: report building, scopes (impact analysis), policy from config."""

from app.config import ValidationSettings
from app.validation import CheckScope, FormattingValidator, ValidationSubject, default_checks
from app.validation.checks.base import FormattingCheck
from app.validation.models import CheckCategory
from tests.validation.conftest import compiled


def _validate(ctx, settings=None, scopes=None, checks=None):
    validator = FormattingValidator(checks or default_checks(), settings or ValidationSettings())
    return validator.validate_context(ctx, scopes)


def test_compliant_generic_paper_passes(make_ctx):
    report = _validate(make_ctx())
    assert report.passed and report.error_count == 0, [f.message for f in report.failures]
    assert (report.journal_id, report.article_type) == ("generic", "research")
    assert report.profile_version == "2026.10"


def test_report_counts_and_failures(make_ctx):
    report = _validate(make_ctx("elsevier"))
    assert not report.passed
    assert report.error_count == len([f for f in report.failures if f.severity == "error"])
    assert {f.check_id for f in report.failures} >= {"front_matter.highlights", "statements.mandatory"}


def test_text_scope_skips_layout_only_checks(make_ctx):
    """After a text-only change (humanisation), layout-only checks need not re-run."""
    report = _validate(make_ctx(), scopes=[CheckScope.TEXT])
    ran = {r.check_id for r in report.results}
    assert "layout.document_class" not in ran and "layout.columns" not in ran
    assert {"front_matter.abstract", "content.preserved"} <= ran
    assert report.scopes == [CheckScope.TEXT]


def test_config_disables_and_downgrades_checks(make_ctx):
    settings = ValidationSettings(
        disabled_checks=["front_matter.highlights"],
        severity_overrides={"statements.mandatory": "warning"},
    )
    report = _validate(make_ctx("elsevier"), settings=settings)
    assert "front_matter.highlights" not in {r.check_id for r in report.results}
    assert all(r.severity == "warning" for r in report.results if r.check_id == "statements.mandatory")


def test_a_crashing_check_is_reported_not_fatal(make_ctx):
    class Broken(FormattingCheck):
        id, category, description = "test.broken", CheckCategory.BUILD, "always crashes"

        def run(self, ctx):
            raise RuntimeError("boom")

    report = _validate(make_ctx(), checks=[Broken(), *default_checks()])
    [broken] = [r for r in report.results if r.check_id == "test.broken"]
    assert not broken.passed and "boom" in broken.message
    assert len(report.results) > 1  # the other checks still ran


def test_describe_lists_every_check():
    infos = FormattingValidator(default_checks(), ValidationSettings()).describe()
    assert len(infos) == len(default_checks())
    assert len({i.id for i in infos}) == len(infos)  # ids are unique


def test_unreadable_pdf_does_not_break_validation(make_ctx):
    ctx = make_ctx()
    subject = ValidationSubject(ctx.manuscript, ctx.requirements, ctx.latex, compiled())  # b"%PDF" is not a real PDF
    report = FormattingValidator(default_checks(), ValidationSettings()).validate(subject)
    ran = {r.check_id for r in report.results}
    assert "build.compiles" in ran
    assert not ran & {"layout.columns", "layout.font_size", "content.preserved"}  # skipped, not crashed
