"""
merge.py — Layer Merge Semantics
==================================
* dict  + dict → merged key by key (recursively)
* `key+: [...]` → APPENDS to the inherited list `key`
  (e.g. an article type adding one guidance line to its publisher's)
* anything else → the upper layer REPLACES the lower one
  (lists included: a journal that lists `required_sections` defines the
  complete list).
"""

from __future__ import annotations

import copy
from typing import Any

APPEND_SUFFIX = "+"


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Return a new dict: `override` layered on top of `base`."""
    result = copy.deepcopy(base)
    for key, value in override.items():
        if key.endswith(APPEND_SUFFIX):
            target = key[: -len(APPEND_SUFFIX)]
            # No base list yet (e.g. merging two article-type layers): keep the
            # append marker so it applies once the full rules are layered.
            slot = target if target in result else key
            inherited = result.get(slot, [])
            if not isinstance(value, list) or not isinstance(inherited, list):
                raise ValueError(f"'{key}' can only append a list to a list")
            result[slot] = [*inherited, *copy.deepcopy(value)]
        elif isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result
