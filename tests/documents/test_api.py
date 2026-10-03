"""Document endpoints."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client(make_settings, tmp_path):
    settings = make_settings(
        GROQ_API_KEY="gsk-test",
        STORAGE__LOCAL_PATH=str(tmp_path),
        DOCUMENTS__SECTION_DETECTION="heuristic",  # no network in API tests
        DOCUMENTS__MAX_UPLOAD_MB="1",
    )
    with TestClient(create_app(settings)) as c:
        yield c


def test_formats(client):
    assert client.get("/api/documents/formats").json() == [".docx", ".md", ".pdf", ".tex", ".txt"]


def test_structure_uploaded_file(client, sample_tex):
    res = client.post(
        "/api/documents/structure",
        files={"file": ("paper.tex", sample_tex, "application/x-tex")},
        data={"journal_id": "ieee"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["source"]["source_format"] == "latex"
    assert body["manuscript"]["title"] == "Graph Neural Networks for Traffic Forecasting"
    assert body["report"]["coverage"] == 1.0


def test_structure_pasted_text(client):
    res = client.post("/api/documents/structure", data={"text": "Title\n\n1 Introduction\nHello."})
    assert res.status_code == 200
    assert res.json()["manuscript"]["sections"][0]["heading"] == "Introduction"


@pytest.mark.parametrize(
    "kwargs, status",
    [
        ({"files": {"file": ("paper.odt", b"x")}}, 415),
        ({"files": {"file": ("paper.txt", b"x" * (1_048_576 + 1))}}, 413),
        ({"files": {"file": ("paper.pdf", b"not a pdf")}}, 422),
        ({"data": {"text": "   "}}, 422),
        ({"data": {"text": "x", "journal_id": "nope"}}, 404),
    ],
)
def test_errors(client, kwargs, status):
    assert client.post("/api/documents/structure", **kwargs).status_code == status
