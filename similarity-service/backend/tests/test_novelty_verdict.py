"""Bug 7: the verdict must not overclaim novelty, nor report an AI failure as 'not novel'."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from models import MatchResult, MatchTier
from tools import adjudicator


def _match(flagged: bool, score: float = 0.9) -> MatchResult:
    return MatchResult(
        source_text="our abstract", source_type=MatchTier.MACRO,
        matched_paper_title="Some Paper", similarity_score=score, is_flagged=flagged,
    )


def _llm_returning(content: str) -> MagicMock:
    client = MagicMock()
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )
    return client


@pytest.fixture
def no_llm(monkeypatch):
    """Fail the test if the LLM is called."""
    client = MagicMock()
    client.chat.completions.create.side_effect = AssertionError("LLM must not be called")
    monkeypatch.setattr(adjudicator, "_client", lambda: client)


def test_no_flags_is_not_called_proof_of_novelty(no_llm):
    is_novel, text = adjudicator.judge_overall_novelty([_match(False)], [], candidates_checked=42)
    assert is_novel is True
    assert "42" in text
    assert "not proof of novelty" in text
    assert "completely novel" not in text


def test_nothing_compared_is_undetermined(no_llm):
    is_novel, text = adjudicator.judge_overall_novelty([], [], candidates_checked=0)
    assert is_novel is None
    assert "could not be assessed" in text


def test_llm_failure_is_undetermined_not_false(monkeypatch):
    client = MagicMock()
    client.chat.completions.create.side_effect = RuntimeError("503 from Groq")
    monkeypatch.setattr(adjudicator, "_client", lambda: client)

    is_novel, text = adjudicator.judge_overall_novelty([_match(True)], [], candidates_checked=10)

    assert is_novel is None
    assert "1 match(es)" in text


def test_llm_verdict_is_used(monkeypatch):
    payload = json.dumps({"is_novel": False, "final_judgement": "Heavy overlap with Some Paper."})
    monkeypatch.setattr(adjudicator, "_client", lambda: _llm_returning(payload))

    assert adjudicator.judge_overall_novelty([_match(True)], [], candidates_checked=10) == (
        False, "Heavy overlap with Some Paper.")


def test_llm_without_boolean_verdict_is_undetermined(monkeypatch):
    payload = json.dumps({"is_novel": "maybe", "final_judgement": ""})
    monkeypatch.setattr(adjudicator, "_client", lambda: _llm_returning(payload))

    is_novel, text = adjudicator.judge_overall_novelty([_match(True)], [], candidates_checked=10)
    assert is_novel is None and text
