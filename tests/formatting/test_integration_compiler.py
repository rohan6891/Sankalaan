"""
Real compilation through the latex-compiler service (Docker).
Skipped automatically when the service is not reachable.

    LATEX_SERVICE_URL=http://127.0.0.1:8080 pytest -m integration
"""

import pytest

from app.formatting.compilation.remote import RemoteLatexCompiler
from app.formatting.conversion.pandoc import RemotePandocConverter
from tests.latex_service import CAPABILITIES, SERVICE_URL, class_installed, requires_latex_service

pytestmark = requires_latex_service


def _cases(catalog):
    for journal in catalog.list_journals():
        for article_type in journal.article_types:
            yield journal.id, article_type.id


async def test_every_installed_journal_class_compiles(catalog, renderer, manuscript):
    compiler = RemoteLatexCompiler(SERVICE_URL, passes=2, timeout_seconds=120)
    checked = 0
    for journal_id, article_type in _cases(catalog):
        req = catalog.resolve(journal_id, article_type)
        if not class_installed(req.template.document_class):
            continue  # e.g. sn-jnl until it is dropped into latex-compiler/texmf/
        rendered = renderer.render(manuscript, req)
        result = await compiler.compile(rendered.source, rendered.engine)
        assert result.success, f"{journal_id}:{article_type} → {result.summary}"
        assert result.pdf.startswith(b"%PDF") and result.diagnostics.page_count >= 1
        checked += 1
    assert checked >= 7


async def test_missing_class_is_explained(catalog, renderer, manuscript):
    if class_installed("sn-jnl"):
        pytest.skip("sn-jnl is installed")
    rendered = renderer.render(manuscript, catalog.resolve("springer", "journal"))
    result = await RemoteLatexCompiler(SERVICE_URL, 1, 60).compile(rendered.source, rendered.engine)
    assert not result.success and "sn-jnl.cls" in result.summary


async def test_docx_export(catalog, renderer, manuscript):
    if not CAPABILITIES["pandoc"]:
        pytest.skip("pandoc not installed in the service")
    source = renderer.render(manuscript, catalog.resolve("ieee")).source
    docx = await RemotePandocConverter(SERVICE_URL, 60).to_docx(source)
    assert docx[:2] == b"PK"  # .docx is a zip archive
