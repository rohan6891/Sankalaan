"""The default profiles shipped with the app are valid and say what we expect."""

import pytest

from app.config import JournalSettings
from app.journals.catalog import JournalCatalog
from app.journals.repository import YamlJournalProfileRepository

SHIPPED_PROFILES = JournalSettings().resolved_profiles_dir


@pytest.fixture(scope="module")
def catalog() -> JournalCatalog:
    return JournalCatalog(YamlJournalProfileRepository(SHIPPED_PROFILES), "generic")


def test_every_journal_and_article_type_resolves(catalog):
    catalog.validate_all()


def test_selector_lists_publishers_but_not_base(catalog):
    ids = [j.id for j in catalog.list_journals()]
    assert sorted(ids) == ["acm", "elsevier", "generic", "ieee", "springer"]


@pytest.mark.parametrize(
    "journal, article_type, document_class, columns, citation_style",
    [
        ("generic", "research", "article", 1, "numeric"),
        ("ieee", "journal", "IEEEtran", 2, "numeric"),
        ("ieee", "conference", "IEEEtran", 2, "numeric"),
        ("acm", "conference", "acmart", 2, "numeric"),
        ("acm", "journal", "acmart", 1, "author-year"),
        ("springer", "journal", "sn-jnl", 1, "numeric"),
        ("springer", "lncs", "llncs", 1, "numeric"),
        ("elsevier", "research", "elsarticle", 1, "numeric"),
        ("elsevier", "review", "elsarticle", 1, "numeric"),
    ],
)
def test_layout_facts(catalog, journal, article_type, document_class, columns, citation_style):
    req = catalog.resolve(journal, article_type)
    assert req.template.document_class == document_class
    assert req.layout.columns == columns
    assert req.citations.style == citation_style


def test_ieee_rules(catalog):
    journal = catalog.resolve("ieee", "journal")
    assert (journal.front_matter.abstract.min_words, journal.front_matter.abstract.max_words) == (150, 250)
    assert journal.front_matter.keywords.label == "Index Terms"
    conference = catalog.resolve("ieee", "conference")
    assert conference.template.class_options == ["conference"]
    assert conference.limits.max_pages == 6
    # publisher guidance + conference-specific line
    assert len(conference.guidance) == 4


def test_elsevier_rules(catalog):
    req = catalog.resolve("elsevier")
    hl = req.front_matter.highlights
    assert (hl.required, hl.min_count, hl.max_count, hl.max_chars_each) == (True, 3, 5, 85)
    assert "author_contributions" in req.mandatory_statements
    assert req.submission.line_numbers is True


def test_springer_journal_declarations(catalog):
    req = catalog.resolve("springer", "journal")
    assert {"funding", "competing_interests", "data_availability"} <= set(req.mandatory_statements)
    assert (req.front_matter.keywords.min_count, req.front_matter.keywords.max_count) == (4, 6)
    assert catalog.resolve("springer", "lncs").mandatory_statements == []


def test_acm_requires_ccs(catalog):
    sc = catalog.resolve("acm").front_matter.subject_classification
    assert sc.required and sc.scheme == "ACM CCS 2012"
