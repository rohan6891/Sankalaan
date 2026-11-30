"""
Validation of REAL compiled PDFs for every installed journal class: the
measured layout (columns, body font size, page size) and the content
coverage must agree with each journal's requirements.
"""

from app.config import RenderingSettings, ValidationSettings
from app.documents.models import Section
from app.formatting.compilation.remote import RemoteLatexCompiler
from app.formatting.rendering.latex.renderer import LatexRenderer
from app.validation import FormattingValidator, ValidationSubject, default_checks
from tests.latex_service import SERVICE_URL, class_installed, requires_latex_service

pytestmark = requires_latex_service

MEASURED_CHECKS = {"build.compiles", "layout.document_class", "layout.columns", "layout.font_size",
                   "layout.paper_size", "layout.line_numbers", "content.preserved"}


async def test_layout_and_content_checks_pass_on_real_pdfs(catalog, manuscript):
    body = "Edge caching cuts latency for video streams in dense urban networks [1]. " * 30
    m = manuscript.model_copy(update={"sections": [
        Section(heading=s.heading, source_heading=s.source_heading, content=f"{body}\n\n{body}")
        for s in manuscript.sections]})
    renderer = LatexRenderer(RenderingSettings().resolved_templates_dir)
    compiler = RemoteLatexCompiler(SERVICE_URL, passes=2, timeout_seconds=120)
    validator = FormattingValidator(default_checks(), ValidationSettings())

    checked = 0
    for journal in catalog.list_journals():
        for article_type in journal.article_types:
            req = catalog.resolve(journal.id, article_type.id)
            if not class_installed(req.template.document_class):
                continue
            doc = renderer.render(m, req)
            report = validator.validate(ValidationSubject(m, req, doc.source, await compiler.compile(doc.source, doc.engine)))
            wrong = [f"{r.check_id}: {r.message} ({r.expected} vs {r.actual})"
                     for r in report.failures if r.check_id in MEASURED_CHECKS]
            assert not wrong, f"{journal.id}:{article_type.id} → {wrong}"
            checked += 1
    assert checked >= 8
