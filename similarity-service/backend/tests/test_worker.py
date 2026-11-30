"""The pipeline wiring: self-exclusion, honest verdicts, error reporting, cleanup (all tools stubbed)."""

import sys
import types
from unittest.mock import MagicMock

import pytest

from models import CandidatePaper, ExtractionResult, MatchResult, MatchTier

# Stand-in for tools.vector_math so the worker imports without torch / the model.
_fake_vm = types.ModuleType("tools.vector_math")
_fake_vm.run_alignment = lambda *a, **k: ([], [])
_fake_vm.encode_texts = lambda *a, **k: []
_fake_vm.cosine_similarity = lambda *a, **k: 0.0
sys.modules.setdefault("tools.vector_math", _fake_vm)

import worker  # noqa: E402

TITLE = "Graph Neural Networks for Molecule Property Prediction"


@pytest.fixture
def pipeline(monkeypatch):
    published = []
    redis = MagicMock()
    redis.get.return_value = b"%PDF-fake"
    monkeypatch.setattr(worker, "_redis", redis)
    monkeypatch.setattr(worker, "broadcast", lambda *a: None)
    monkeypatch.setattr(worker, "publish_result", lambda task_id, report: published.append(report))
    monkeypatch.setattr(worker, "publish_error", lambda task_id, msg: published.append(("error", msg)))
    monkeypatch.setattr(worker, "extract_document", lambda pdf: ExtractionResult(
        extracted_title=TITLE, extracted_abstract="We predict molecule properties.", claims=["claim one"]))
    monkeypatch.setattr(worker, "explain_matches", lambda t1, t2: (t1, t2))
    return types.SimpleNamespace(published=published, redis=redis, monkeypatch=monkeypatch)


def _candidate(pid, title):
    return CandidatePaper(paper_id=pid, title=title, abstract="abs", embedding=[1.0, 0.0])


def _tier1(candidates):
    return [MatchResult(source_text="a", source_type=MatchTier.MACRO, matched_paper_title=c.title,
                        similarity_score=0.5, is_flagged=False) for c in candidates]


def test_uploaded_paper_is_excluded_and_reported(pipeline):
    pipeline.monkeypatch.setattr(worker, "retrieve_candidates", lambda a, c: [
        _candidate("self", TITLE), _candidate("other", "Message Passing for Quantum Chemistry")])
    seen = {}

    def fake_alignment(title, abstract, claims, candidates):
        seen["ids"] = [c.paper_id for c in candidates]
        return _tier1(candidates), []

    pipeline.monkeypatch.setattr(worker, "run_alignment", fake_alignment)

    worker.process_paper("task-1")

    assert seen["ids"] == ["other"]
    report = pipeline.published[-1]
    assert [e.title for e in report.excluded_sources] == [TITLE]
    assert report.candidates_checked == 1
    assert report.is_novel is True and "not proof of novelty" in report.final_judgement
    pipeline.redis.delete.assert_called_with("pdf:task-1")


def test_no_candidates_is_undetermined_not_novel(pipeline):
    pipeline.monkeypatch.setattr(worker, "retrieve_candidates", lambda a, c: [_candidate("self", TITLE)])

    worker.process_paper("task-2")

    report = pipeline.published[-1]
    assert report.is_novel is None
    assert "could not be assessed" in report.final_judgement
    assert len(report.excluded_sources) == 1


def test_failure_publishes_error_and_still_cleans_up(pipeline):
    def boom(pdf):
        raise RuntimeError("Groq extraction failed")

    pipeline.monkeypatch.setattr(worker, "extract_document", boom)

    worker.process_paper("task-3")

    assert pipeline.published[-1] == ("error", "Groq extraction failed")
    pipeline.redis.delete.assert_called_with("pdf:task-3")
