"""Bugs 2 & 3: CLS pooling and the right adapter per tier (needs torch; no model download)."""

from types import SimpleNamespace

import numpy as np
import pytest

try:
    import torch
    from tools import vector_math
except (ImportError, OSError) as exc:  # OSError: torch DLLs blocked / missing
    pytest.skip(f"torch unavailable: {exc}", allow_module_level=True)

from models import CandidatePaper


def test_cls_pool_takes_first_token_not_mean():
    hidden = torch.tensor([[[1.0, 2.0], [100.0, 100.0], [100.0, 100.0]]])  # (batch=1, seq=3, dim=2)
    np.testing.assert_allclose(vector_math.cls_pool(hidden), [[1.0, 2.0]])


def test_tiers_use_their_own_adapter_and_inputs(monkeypatch):
    calls = []
    unit = {"a": np.array([1.0, 0.0]), "b": np.array([0.0, 1.0])}

    def fake_encode(texts, adapter=vector_math.PROXIMITY):
        calls.append((list(texts), adapter))
        return [unit["a"] if "about A" in t else unit["b"] for t in texts]

    monkeypatch.setattr(vector_math, "encode_texts", fake_encode)
    monkeypatch.setattr(vector_math, "_load_specter2", lambda: (SimpleNamespace(sep_token="[SEP]"), None))

    candidates = [
        CandidatePaper(paper_id="1", title="A", abstract="x", embedding=[1.0, 0.0]),
        CandidatePaper(paper_id="2", title="B", abstract="y", embedding=[-1.0, 0.0]),
        CandidatePaper(paper_id="3", title="no embedding", abstract="z", embedding=None),
    ]
    tier1, tier2 = vector_math.run_alignment("T", "about A", ["claim about B", "claim about A"], candidates)

    # Tier 1: title[SEP]abstract through the proximity adapter
    assert calls[0] == (["T[SEP]about A"], vector_math.PROXIMITY)
    # Tier 2: the bare claims through the ad-hoc query adapter (no title prefix)
    assert calls[1] == (["claim about B", "claim about A"], vector_math.ADHOC_QUERY)

    assert len(tier1) == 2                       # candidate without an embedding skipped
    assert tier1[1].similarity_score == 0.0      # cosine -1 clamped, no ValidationError
    assert tier2[1].matched_paper_title == "A"   # best candidate chosen per claim
    assert tier2[1].similarity_score == 1.0
