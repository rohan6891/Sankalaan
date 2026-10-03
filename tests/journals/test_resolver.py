"""Layered resolution: base → publisher → journal → article type → overrides."""

import pytest

from app.journals.errors import (
    ArticleTypeNotFoundError,
    InvalidRequirementsError,
    JournalNotFoundError,
    ProfileConfigurationError,
)

JOURNAL_LAYER = {
    "id": "test-journal",
    "name": "Test Journal",
    "publisher": "Elsevier",
    "extends": "elsevier",
    "version": "2026.10",
    "requirements": {
        "front_matter": {"abstract": {"max_words": 200}},
        "limits": {"max_pages": 30},
        "guidance+": ["Graphical abstract encouraged."],
    },
    "article_types": {
        "research": {"requirements": {"limits": {"max_words": 8000}}},
        "letter": {"label": "Letter", "requirements": {"limits": {"max_pages": 4}}},
    },
}


def test_journal_layer_inherits_and_overrides(add_profile, make_catalog):
    add_profile(JOURNAL_LAYER)
    req = make_catalog().resolve("test-journal")

    assert req.layers == ["base", "elsevier", "test-journal", "test-journal:research"]
    # from base
    assert req.structure.section_aliases["Conclusion"]
    # from publisher
    assert req.template.document_class == "elsarticle"
    assert req.front_matter.highlights.max_chars_each == 85
    # journal overrides publisher
    assert req.front_matter.abstract.max_words == 200
    assert req.limits.max_pages == 30
    # article type refined by the journal layer
    assert req.limits.max_words == 8000
    # guidance appended, not replaced
    assert req.guidance[-1] == "Graphical abstract encouraged."
    assert len(req.guidance) > 1


def test_article_types_merge_along_chain(add_profile, make_catalog):
    add_profile(JOURNAL_LAYER)
    catalog = make_catalog()
    summary = catalog.get_summary("test-journal")
    assert {t.id for t in summary.article_types} == {"research", "review", "letter"}
    # label inherited from the publisher's 'research' type
    assert next(t for t in summary.article_types if t.id == "research").label == "Research article"
    assert catalog.resolve("test-journal", "letter").limits.max_pages == 4


def test_user_overrides_are_the_top_layer(make_catalog):
    req = make_catalog().resolve("ieee", "journal", {"layout": {"columns": 1}})
    assert req.layout.columns == 1
    assert req.layers[-1] == "user-overrides"
    assert req.layout.font_size_pt == 10  # untouched values keep inherited data


def test_invalid_overrides_rejected(make_catalog):
    with pytest.raises(InvalidRequirementsError):
        make_catalog().resolve("ieee", overrides={"layout": {"columns": 3}})
    with pytest.raises(InvalidRequirementsError):
        make_catalog().resolve("ieee", overrides={"layout": {"colums": 1}})  # typo


def test_default_profile_and_article_type(make_catalog):
    req = make_catalog(default_profile="ieee").resolve()
    assert (req.profile_id, req.article_type) == ("ieee", "journal")


def test_unknown_journal_and_article_type(make_catalog):
    catalog = make_catalog()
    with pytest.raises(JournalNotFoundError):
        catalog.resolve("nature-of-nothing")
    with pytest.raises(ArticleTypeNotFoundError, match="journal, conference"):
        catalog.resolve("ieee", "poster")


def test_inheritance_cycle_detected(add_profile, make_catalog):
    add_profile({"id": "a", "name": "A", "publisher": "X", "version": "1", "extends": "b"})
    add_profile({"id": "b", "name": "B", "publisher": "X", "version": "1", "extends": "a"})
    with pytest.raises(ProfileConfigurationError, match="cycle"):
        make_catalog().resolve("a")


def test_unknown_parent_detected(add_profile, make_catalog):
    add_profile({"id": "orphan", "name": "O", "publisher": "X", "version": "1", "extends": "missing"})
    with pytest.raises(ProfileConfigurationError, match="unknown profile 'missing'"):
        make_catalog().validate_all()


def test_duplicate_profile_id_rejected(add_profile, make_catalog):
    add_profile({**JOURNAL_LAYER, "id": "ieee"}, filename="dup.yaml")
    with pytest.raises(ProfileConfigurationError, match="Duplicate profile id 'ieee'"):
        make_catalog()


def test_unknown_field_in_profile_rejected(add_profile, make_catalog):
    add_profile({**JOURNAL_LAYER, "extnds": "elsevier"})
    with pytest.raises(ProfileConfigurationError, match="test-journal.yaml"):
        make_catalog()


def test_invalid_rule_value_caught_by_validate_all(add_profile, make_catalog):
    add_profile({**JOURNAL_LAYER, "requirements": {"layout": {"paper": "a3"}}})
    with pytest.raises(InvalidRequirementsError):
        make_catalog().validate_all()


def test_section_alias_matching(make_catalog):
    structure = make_catalog().resolve("generic").structure
    assert structure.matches("Methodology", "Materials and Methods")
    assert structure.matches("Conclusion", "conclusions")
    assert not structure.matches("Results", "Introduction")
