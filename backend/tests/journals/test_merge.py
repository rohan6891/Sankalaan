"""Layer merge semantics."""

import pytest

from app.journals.merge import deep_merge


def test_maps_merge_recursively_without_mutating_inputs():
    base = {"layout": {"columns": 1, "font_size_pt": 11}}
    override = {"layout": {"columns": 2}}
    merged = deep_merge(base, override)
    assert merged == {"layout": {"columns": 2, "font_size_pt": 11}}
    assert base == {"layout": {"columns": 1, "font_size_pt": 11}}


def test_lists_and_scalars_are_replaced():
    merged = deep_merge({"sections": ["A", "B"], "max": 5}, {"sections": ["C"], "max": None})
    assert merged == {"sections": ["C"], "max": None}


def test_plus_suffix_appends_to_inherited_list():
    merged = deep_merge({"guidance": ["a"]}, {"guidance+": ["b", "c"]})
    assert merged == {"guidance": ["a", "b", "c"]}


def test_append_marker_survives_until_a_base_list_exists():
    type_layers = deep_merge({"guidance+": ["x"]}, {"guidance+": ["y"]})
    assert type_layers == {"guidance+": ["x", "y"]}
    assert deep_merge({"guidance": ["base"]}, type_layers) == {"guidance": ["base", "x", "y"]}


def test_append_to_non_list_rejected():
    with pytest.raises(ValueError):
        deep_merge({"guidance": "text"}, {"guidance+": ["x"]})
