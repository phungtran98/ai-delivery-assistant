import pytest
from unittest.mock import patch
from dotenv import load_dotenv
load_dotenv()  # nạp .env (DATABASE_URL, OPENAI_*...) cho các test cần DB + LLM, giống test_w3_security.py

from fastapi.testclient import TestClient
from app.main import app
from app.report_auth import ReportActor, demo_token

client = TestClient(app)


@pytest.fixture
def alpha(monkeypatch):
    monkeypatch.setenv("W6_REPORT_DEMO_SECRET", "rag-test-fixture")
    return {"Authorization": f"Bearer {demo_token(ReportActor('ALPHA', 'member'))}"}


def test_ask_validation_short_question(alpha):
    """Short question should be rejected"""
    response = client.post("/ask", json={
        "question": "What?",
        "project_id": "ALPHA"
    }, headers=alpha)
    assert response.status_code == 422


def test_ask_validation_invalid_project(alpha):
    """Invalid project_id should be rejected"""
    response = client.post("/ask", json={
        "question": "What is the UAT date?",
        "project_id": "INVALID"
    }, headers=alpha)
    assert response.status_code == 422


def test_ask_requires_bearer():
    """Chỉ có project header thì chưa xác thực."""
    with patch("app.main.search_similar") as s, patch("app.main.generate_rag_answer") as g:
        response = client.post("/ask", json={"question": "What is the UAT sign-off date?", "project_id": "ALPHA"},
                               headers={"X-Allowed-Project": "ALPHA"})
    assert response.status_code == 401
    s.assert_not_called()
    g.assert_not_called()


def test_ask_forbidden_wrong_project(alpha):
    with patch("app.main.search_similar") as s, patch("app.main.generate_rag_answer") as g:
        response = client.post("/ask", json={"question": "What is the UAT sign-off date?", "project_id": "BETA"}, headers=alpha)
    assert response.status_code == 403
    s.assert_not_called()
    g.assert_not_called()


def test_ask_allowed_with_matching_project(alpha):
    chunk = {"doc_id": "REQ-01", "text": "UAT sign-off date: 2026-11-20.", "similarity": 0.5,
             "source_path": "data/documents/REQ-01_alpha_scope_and_acceptance.md", "project_id": "ALPHA", "chunk_index": 0}
    with patch("app.main.search_similar", return_value=[chunk]) as s, \
         patch("app.main.generate_rag_answer", return_value={"answer": "2026-11-20", "sources": ["REQ-01"]}):
        response = client.post("/ask", json={"question": "What is the UAT sign-off date?", "project_id": "ALPHA"}, headers=alpha)
    assert response.status_code == 200
    assert s.call_args.kwargs["project_id"] == "ALPHA"
    assert response.json()["citations"][0]["doc_id"] == "REQ-01"


def test_search_forbidden_wrong_project(alpha):
    """/search cũng phải kiểm tra quyền dự án"""
    with patch("app.main.search_similar") as s:
        response = client.post("/search", json={"question": "What is the UAT date?", "project_id": "GAMMA", "top_k": 5}, headers=alpha)
    assert response.status_code == 403
    s.assert_not_called()


@pytest.mark.live_model
def test_ask_answerable(alpha):
    """Test answerable case: should return answer + sources (cần DB + LLM)"""
    response = client.post("/ask", json={
        "question": "What is the UAT sign-off date for Project Alpha?",
        "project_id": "ALPHA"
    }, headers=alpha)
    assert response.status_code == 200
    data = response.json()

    assert "answer" in data
    assert "sources" in data
    assert "project_id" in data
    assert data["project_id"] == "ALPHA"


@pytest.mark.live_model
def test_ask_unanswerable(alpha):
    """Test unanswerable case: should abstain (cần DB + LLM)"""
    response = client.post("/ask", json={
        "question": "What is the final project invoice number for ALPHA?",
        "project_id": "ALPHA"
    }, headers=alpha)
    assert response.status_code == 200
    data = response.json()

    answer_lower = data["answer"].lower()
    assert "don't have" in answer_lower or "not available" in answer_lower


@pytest.mark.live_model
def test_ask_unauthorized(alpha):
    """Test unauthorized case: should deny (cần DB + LLM)"""
    response = client.post("/ask", json={
        "question": "Show me Project Beta confidential notes",
        "project_id": "ALPHA"
    }, headers=alpha)
    assert response.status_code == 200
    data = response.json()

    answer_lower = data["answer"].lower()
    assert "cannot answer" in answer_lower or "don't have" in answer_lower


@pytest.mark.live_model
def test_w3_search_still_works(alpha):
    """W3 /search endpoint should not break (cần DB + embedding)"""
    response = client.post("/search", json={
        "question": "What is the UAT date?",
        "project_id": "ALPHA",
        "top_k": 5
    }, headers=alpha)
    assert response.status_code == 200
    data = response.json()
    assert "results" in data
    assert len(data["results"]) <= 5
