"""Workspace API: sessions, upload, runs, answers, WebSocket — real routing, fake agent."""

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_workspace
from app.documents.extraction.registry import ExtractorRegistry, default_extractors
from app.documents.processor import DocumentProcessor
from app.documents.structuring.assembler import ManuscriptAssembler
from app.documents.structuring.heuristic import HeuristicSectionDetector
from app.main import create_app
from app.services.formatting_service import FormattingService
from app.validation import FormattingValidator, default_checks
from tests.conftest import TEXT_ONLY_VALIDATION
from tests.samples import PAPER
from tests.stubs import FakeCompiler


@pytest.fixture
def client(make_settings, tmp_path, make_agent):
    app = create_app(make_settings(GROQ_API_KEY="gsk-test", STORAGE__LOCAL_PATH=str(tmp_path)))
    with TestClient(app) as test_client:
        container = app.state.container
        compiler = FakeCompiler()
        workspace = FormattingService(
            repository=container.repository, versions=container.versions, journals=container.journals,
            documents=DocumentProcessor(ExtractorRegistry(default_extractors(), [".txt"]),
                                        HeuristicSectionDetector(), ManuscriptAssembler(), 10**6),
            agent=make_agent(compiler=compiler), compiler=compiler,
            validator=FormattingValidator(default_checks(), TEXT_ONLY_VALIDATION),
            max_sessions_listed=50, default_title="Untitled paper",
        )
        app.dependency_overrides[get_workspace] = lambda: workspace
        yield test_client


def _new_session(client, **body) -> dict:
    response = client.post("/api/sessions", json=body)
    assert response.status_code == 201
    return response.json()


def test_session_crud(client):
    session = _new_session(client, journal_id="ieee")
    assert (session["journal_id"], session["article_type"], session["status"]) == ("ieee", "journal", "idle")
    assert any(s["id"] == session["id"] for s in client.get("/api/sessions").json())
    patched = client.patch(f"/api/sessions/{session['id']}", json={"title": "My paper", "journal_id": "acm"}).json()
    assert (patched["title"], patched["journal_id"], patched["article_type"]) == ("My paper", "acm", "conference")
    assert client.delete(f"/api/sessions/{session['id']}").status_code == 204
    assert client.get(f"/api/sessions/{session['id']}").status_code == 404


def test_upload_run_answer_flow(client):
    sid = _new_session(client, journal_id="elsevier")["id"]
    uploaded = client.post(f"/api/sessions/{sid}/document", data={"text": PAPER}).json()
    assert uploaded["version"]["number"] == 1 and uploaded["version"]["kind"] == "original"

    events = client.post(f"/api/sessions/{sid}/runs", json={}).json()
    assert events[-1]["type"] == "questions"
    questions = client.get(f"/api/sessions/{sid}/questions").json()
    assert questions and client.get(f"/api/sessions/{sid}").json()["status"] == "awaiting_input"

    events = client.post(f"/api/sessions/{sid}/answers",
                         json={"answers": {q["id"]: "Not applicable." for q in questions}}).json()
    assert [e["type"] for e in events][-2:] == ["version", "done"]
    versions = client.get(f"/api/sessions/{sid}/versions").json()
    assert [(v["number"], v["kind"]) for v in versions] == [(1, "original"), (2, "formatted")]
    roles = [m["role"] for m in client.get(f"/api/sessions/{sid}/messages").json()]
    assert roles == ["event", "user", "assistant", "user", "assistant"]


def test_websocket_streams_a_run(client):
    sid = _new_session(client)["id"]
    client.post(f"/api/sessions/{sid}/document", data={"text": PAPER})
    with client.websocket_connect(f"/ws/agent/{sid}") as ws:
        ws.send_json({"command": "run"})
        types = []
        while not types or types[-1] not in ("done", "questions", "error"):
            types.append(ws.receive_json()["type"])
        assert types[0] == "status" and types[-2:] == ["version", "done"]
        ws.send_json({"command": "answer", "answers": {}})  # nothing pending → reported, socket stays open
        assert ws.receive_json() == {"type": "error", "message": "The agent is not waiting for answers in this session", "data": {}}


def test_error_mapping(client):
    sid = _new_session(client)["id"]
    assert client.post(f"/api/sessions/{sid}/runs", json={}).status_code == 409  # no paper yet
    assert client.post(f"/api/sessions/{sid}/answers", json={"answers": {}}).status_code == 409
    assert client.post("/api/sessions/missing/runs", json={}).status_code == 404
    assert client.post("/api/sessions", json={"journal_id": "nope"}).status_code == 404
    assert client.post(f"/api/sessions/{sid}/document", data={}).status_code == 422
