"""Renderer: journal-driven LaTeX output (no TeX install needed)."""

import pytest

from app.config import RenderingSettings
from app.documents.models import Manuscript, Section
from app.formatting.errors import TemplateNotFoundError
from app.formatting.rendering.latex import escaping


# ── escaping ──────────────────────────────────────────────────

def test_escape_every_special_character_once():
    assert escaping.escape_text(r"50% & $5 #1 a_b {x} ~ ^ \ ") == (
        r"50\% \& \$5 \#1 a\_b \{x\} \textasciitilde{} \textasciicircum{} \textbackslash{} "
    )


def test_body_joins_wrapped_lines_and_keeps_paragraphs():
    assert escaping.body("a\nb\n\n\nc") == "a b\n\nc"


def test_latex_content_passes_through_untouched():
    source = r"Traffic~\cite{x} with $x^2$."
    assert escaping.body(source, "latex") == source
    assert escaping.inline(source, "latex") == source


# ── every journal renders with its own class ──────────────────

def _all_types(catalog):
    return [(j.id, t.id) for j in catalog.list_journals() for t in j.article_types]


def test_every_journal_and_article_type_renders(catalog, renderer, manuscript):
    for journal_id, article_type in _all_types(catalog):
        req = catalog.resolve(journal_id, article_type)
        out = renderer.render(manuscript, req)
        first_line = out.source.splitlines()[0]
        assert first_line.endswith("{" + req.template.document_class + "}"), (journal_id, first_line)
        assert out.template == req.template.template
        assert out.engine == req.template.engine
        assert out.source.rstrip().endswith(r"\end{document}")
        assert r"Edge Caching: 50\% Faster \& Cheaper" in out.source  # escaped title everywhere


def test_body_sections_numbering_and_references(catalog, renderer, manuscript):
    source = renderer.render(manuscript, catalog.resolve("ieee", "conference")).source
    assert "\\section{Introduction}\nVideo is big \\& wrapped across lines.\n\nNew paragraph." in source
    assert "\\subsection{Data}" in source
    assert "\\section*{Acknowledgements}" in source  # unnumbered by profile rule
    assert "\\begin{thebibliography}{2}" in source
    assert "\\bibitem{ref1} A. B, Caching \\#1, 2020." in source


@pytest.mark.parametrize(
    "journal, article_type, expected",
    [
        ("ieee", "conference", [r"\IEEEauthorblockN{Jane Doe, John Smith}", r"\IEEEauthorblockA{School of Computing", r"\begin{IEEEkeywords}", "caching, video\\_streaming"]),
        ("ieee", "journal", [r"\author{Jane Doe, John Smith\thanks{School of Computing, Example University, India}}"]),
        ("acm", "conference", [r"\affiliation{\institution{School of Computing, Example University}\country{India}}", r"\keywords{caching"]),
        ("springer", "lncs", [r"\author{Jane Doe\inst{1} \and John Smith\inst{1}}", r"\keywords{caching \and video\_streaming}"]),
        ("elsevier", "research", [r"\begin{frontmatter}", r"\author[1]{Jane Doe}", r"\affiliation[1]{organization=", r"caching \sep video\_streaming", r"\linenumbers"]),
        ("springer", "journal", [r"\affil[1]{School of Computing", r"\abstract{We cut cost"]),
        ("generic", "research", [r"\documentclass[12pt,a4paper]{article}", r"\usepackage[margin=1in]{geometry}", r"\setstretch{1.5}"]),
    ],
)
def test_class_specific_front_matter(catalog, renderer, manuscript, journal, article_type, expected):
    source = renderer.render(manuscript, catalog.resolve(journal, article_type)).source
    for fragment in expected:
        assert fragment in source, fragment


@pytest.mark.parametrize(
    "affiliation, institution, country",
    [
        ("IIT Delhi, New Delhi, India", "IIT Delhi, New Delhi", "India"),
        ("Example University", "Example University", None),  # country is never guessed
    ],
)
def test_split_affiliation(affiliation, institution, country):
    from app.documents.affiliations import split_affiliation

    parts = split_affiliation(affiliation)
    assert (parts.institution, parts.country) == (institution, country)


def test_equal_counts_are_not_treated_as_an_author_mapping(catalog, renderer, manuscript):
    """2 authors + 2 affiliation lines ('Dept.' + 'University') must not be paired 1:1."""
    m = manuscript.model_copy(update={"affiliations": ["Dept. of CS", "University of Tech"]})
    elsevier = renderer.render(m, catalog.resolve("elsevier")).source
    assert r"\author{Jane Doe}" in elsevier and r"\author[1]" not in elsevier
    ieee = renderer.render(m, catalog.resolve("ieee", "conference")).source
    assert r"\IEEEauthorblockA{Dept. of CS \\ University of Tech}" in ieee


def test_acm_abstract_precedes_maketitle(catalog, renderer, manuscript):
    source = renderer.render(manuscript, catalog.resolve("acm")).source
    assert source.index(r"\begin{abstract}") < source.index(r"\maketitle")


def test_double_blind_hides_authors(catalog, renderer, manuscript):
    blind = {"submission": {"double_blind": True}}
    generic = renderer.render(manuscript, catalog.resolve("generic", overrides=blind)).source
    assert "Jane Doe" not in generic
    acm = renderer.render(manuscript, catalog.resolve("acm", overrides=blind)).source
    assert r"\documentclass[sigconf,review,anonymous]{acmart}" in acm  # acmart anonymises itself


def test_layout_overrides_change_class_options(catalog, renderer, manuscript):
    source = renderer.render(manuscript, catalog.resolve("generic", overrides={"layout": {"columns": 2}})).source
    assert source.splitlines()[0] == r"\documentclass[12pt,a4paper,twocolumn]{article}"


def test_text_before_first_part_is_kept_without_heading(catalog, renderer):
    m = Manuscript(content_format="plain", preamble="Loose text 100%.", sections=[
        Section(heading="Intro", source_heading="Intro", content="x")])
    source = renderer.render(m, catalog.resolve()).source
    assert "Loose text 100\\%." in source
    assert r"\section{}" not in source and r"\section*{}" not in source


def test_latex_manuscript_keeps_markup(catalog, renderer):
    m = Manuscript(content_format="latex", title=r"GNNs for $k$-hop", sections=[
        Section(heading="Intro", source_heading="Intro", content=r"See~\cite{a} and $x^2$.")])
    source = renderer.render(m, catalog.resolve("ieee")).source
    assert r"\title{GNNs for $k$-hop}" in source and r"See~\cite{a} and $x^2$." in source


def test_latex_citation_keys_are_kept_plain_references_numbered(catalog, renderer):
    latex = Manuscript(content_format="latex", references=[r"\bibitem{smith2020} J. Smith, 2020."])
    assert r"\bibitem{smith2020} J. Smith, 2020." in renderer.render(latex, catalog.resolve()).source
    plain = Manuscript(content_format="plain", references=["J. Smith, 2020."])
    assert r"\bibitem{ref1} J. Smith, 2020." in renderer.render(plain, catalog.resolve()).source


def test_heading_depth_is_capped_by_journal(catalog, renderer):
    m = Manuscript(content_format="plain", sections=[Section(heading="Deep", source_heading="Deep", level=4, content="x")])
    capped = catalog.resolve("generic", overrides={"structure": {"max_heading_depth": 2}})
    assert r"\subsection{Deep}" in renderer.render(m, capped).source


def test_unknown_template_raises(catalog, manuscript):
    from app.formatting.rendering.latex.renderer import LatexRenderer

    req = catalog.resolve("generic", overrides={"template": {"template": "missing.tex.j2"}})
    with pytest.raises(TemplateNotFoundError, match="missing.tex.j2"):
        LatexRenderer(RenderingSettings().resolved_templates_dir).render(manuscript, req)
