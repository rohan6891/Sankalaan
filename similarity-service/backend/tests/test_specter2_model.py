"""
Real-model check for bugs 2 & 3 (opt-in: RUN_MODEL_TESTS=1).

Downloads SPECTER2 (~440 MB) and calls the Semantic Scholar API, so it is
skipped by default. It proves that local embeddings now live in the same
space as Semantic Scholar's precomputed `specter_v2` vectors — the vectors
every Tier 1 / Tier 2 score is computed against.
"""

import os
import time

import numpy as np
import pytest

pytestmark = pytest.mark.model

if os.environ.get("RUN_MODEL_TESTS") != "1":
    pytest.skip("set RUN_MODEL_TESTS=1 to run the SPECTER2 model tests", allow_module_level=True)

import httpx  # noqa: E402
import torch  # noqa: E402
from adapters import AdapterSetup  # noqa: E402

from tools import vector_math  # noqa: E402

TRANSFORMER = "arXiv:1706.03762"  # Attention Is All You Need
RESNET = "arXiv:1512.03385"       # Deep Residual Learning for Image Recognition


def _s2_paper(paper_id: str) -> dict:
    url = f"https://api.semanticscholar.org/graph/v1/paper/{paper_id}"
    key = os.environ.get("SEMANTIC_SCHOLAR_API_KEY")
    headers = {"x-api-key": key} if key else {}
    # same pacing as the app: stay under the key's 1 request/second limit
    time.sleep(float(os.environ.get("SEMANTIC_SCHOLAR_REQUEST_DELAY_SECONDS", "1.1")))
    for attempt in range(6):
        response = httpx.get(url, params={"fields": "title,abstract,embedding.specter_v2"},
                             headers=headers, timeout=30)
        if response.status_code != 429:
            response.raise_for_status()
            return response.json()
        time.sleep(5 * (attempt + 1))
    pytest.skip("Semantic Scholar rate limit (429) — set SEMANTIC_SCHOLAR_API_KEY or retry later")


@pytest.fixture(scope="module")
def papers() -> dict:
    return {key: _s2_paper(pid) for key, pid in {"transformer": TRANSFORMER, "resnet": RESNET}.items()}


def _cos(a, b) -> float:
    return vector_math.cosine_similarity(np.asarray(a), np.asarray(b))


def _mean_pooled(text: str) -> np.ndarray:
    """The old (buggy) pooling, for comparison."""
    tokenizer, model = vector_math._load_specter2()
    inputs = tokenizer([text], return_tensors="pt", truncation=True, max_length=512, return_token_type_ids=False)
    with torch.no_grad(), AdapterSetup(vector_math.PROXIMITY):
        hidden = model(**inputs).last_hidden_state
    mask = inputs["attention_mask"].unsqueeze(-1).float()
    return ((hidden * mask).sum(1) / mask.sum(1)).squeeze(0).numpy()


def test_local_cls_embedding_matches_semantic_scholar(papers):
    paper = papers["transformer"]
    tokenizer, _ = vector_math._load_specter2()
    text = f"{paper['title']}{tokenizer.sep_token}{paper['abstract']}"
    remote = paper["embedding"]["vector"]

    cls_score = _cos(vector_math.encode_texts([text], vector_math.PROXIMITY)[0], remote)
    mean_score = _cos(_mean_pooled(text), remote)
    print(f"\ncosine vs S2 specter_v2 — CLS pooling: {cls_score:.4f}, old mean pooling: {mean_score:.4f}")

    assert cls_score > mean_score
    assert cls_score >= 0.95


def test_query_adapter_ranks_the_right_paper_first(papers):
    claim = "A sequence transduction model based solely on attention mechanisms, dispensing with recurrence."
    vec = vector_math.encode_texts([claim], vector_math.ADHOC_QUERY)[0]
    own = _cos(vec, papers["transformer"]["embedding"]["vector"])
    other = _cos(vec, papers["resnet"]["embedding"]["vector"])
    print(f"\nclaim vs Transformer paper: {own:.4f}, vs ResNet paper: {other:.4f}")

    assert own > other
