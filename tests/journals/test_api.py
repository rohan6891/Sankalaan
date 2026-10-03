"""Journal endpoints and journal-aware session creation."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(make_settings, tmp_path):
    settings = make_settings(GROQ_API_KEY="gsk-test", STORAGE__LOCAL_PATH=str(tmp_path))
    with TestClient(create_app(settings)) as c:
        yield c


def test_list_journals_for_selector(client):
    journals = client.get("/api/journals").json()
    ieee = next(j for j in journals if j["id"] == "ieee")
    assert ieee["default_article_type"] == "journal"
    assert [t["id"] for t in ieee["article_types"]] == ["journal", "conference"]
    assert (ieee["document_class"], ieee["columns"]) == ("IEEEtran", 2)


def test_get_requirements_with_article_type(client):
    req = client.get("/api/journals/ieee/requirements", params={"article_type": "conference"}).json()
    assert req["article_type"] == "conference"
    assert req["limits"]["max_pages"] == 6
    assert req["layers"] == ["base", "ieee", "ieee:conference"]


def test_resolve_with_user_overrides(client):
    res = client.post(
        "/api/journals/elsevier/requirements",
        json={"overrides": {"submission": {"double_blind": True}}},
    )
    assert res.status_code == 200
    assert res.json()["submission"]["double_blind"] is True


def test_error_mapping(client):
    assert client.get("/api/journals/unknown").status_code == 404
    assert client.get("/api/journals/ieee/requirements", params={"article_type": "poster"}).status_code == 404
    bad = client.post("/api/journals/ieee/requirements", json={"overrides": {"layout": {"columns": 5}}})
    assert bad.status_code == 422


def test_session_defaults_to_configured_journal(client):
    session = client.post("/api/sessions", json={}).json()
    assert (session["journal_id"], session["article_type"]) == ("generic", "research")


def test_session_with_journal_and_type(client):
    session = client.post("/api/sessions", json={"journal_id": "acm", "article_type": "journal"}).json()
    assert (session["journal_id"], session["article_type"]) == ("acm", "journal")
    assert client.post("/api/sessions", json={"journal_id": "nope"}).status_code == 404
