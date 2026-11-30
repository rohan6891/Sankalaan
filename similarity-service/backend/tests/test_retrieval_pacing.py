"""retrieve_candidates paces every Semantic Scholar request and retries 429s per the settings."""

import httpx
import pytest

from tools import retrieval


class FakeHttpClient:
    """Stands in for httpx.Client; answers with the queued status codes in order."""

    def __init__(self, statuses):
        self.statuses = list(statuses)
        self.calls = 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, url, params=None, headers=None):
        self.calls += 1
        status = self.statuses.pop(0)
        body = {"data": [{"paperId": f"p{self.calls}", "title": f"Paper {self.calls}",
                          "abstract": "a", "embedding": {"vector": [0.1, 0.2]}}]} if status == 200 else {}
        return httpx.Response(status, json=body, request=httpx.Request("GET", url))


@pytest.fixture
def pipeline(monkeypatch):
    events = []

    class RecordingThrottle:
        def wait(self):
            events.append("throttle")

    monkeypatch.setattr(retrieval, "_s2_throttle", lambda: RecordingThrottle())
    monkeypatch.setattr(retrieval.time, "sleep", lambda s: events.append(("backoff", s)))
    monkeypatch.setattr(retrieval, "_distill_queries_via_groq", lambda a, c: ["query one", "query two"])
    monkeypatch.setattr(retrieval.settings, "SEMANTIC_SCHOLAR_MAX_RETRIES", 3)
    monkeypatch.setattr(retrieval.settings, "SEMANTIC_SCHOLAR_RETRY_BACKOFF_SECONDS", 2.0)

    def run(statuses):
        client = FakeHttpClient(statuses)
        monkeypatch.setattr(retrieval.httpx, "Client", lambda timeout: client)
        return retrieval.retrieve_candidates("abstract", ["claim"]), client

    return events, run


def test_every_request_goes_through_the_throttle(pipeline):
    events, run = pipeline
    candidates, client = run([200, 200])

    assert client.calls == 2
    assert events == ["throttle", "throttle"]      # no fixed sleeps between queries any more
    assert len(candidates) == 2


def test_429_retries_use_configured_backoff_and_are_throttled(pipeline):
    events, run = pipeline
    candidates, client = run([429, 429, 200, 200])

    assert client.calls == 4
    assert events == ["throttle", ("backoff", 2.0), "throttle", ("backoff", 4.0), "throttle", "throttle"]
    assert len(candidates) == 2


def test_gives_up_after_max_retries(pipeline):
    events, run = pipeline
    candidates, client = run([429, 429, 429, 200])

    # query one: 3 attempts (all 429, last one not retried); query two: success
    assert client.calls == 4
    assert [e for e in events if e != "throttle"] == [("backoff", 2.0), ("backoff", 4.0)]
    assert len(candidates) == 1
