import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_ask_validation_short_question():
    """Short question should be rejected"""
    response = client.post("/ask", json={
        "question": "What?",
        "project_id": "ALPHA"
    })
    assert response.status_code == 422


def test_ask_validation_invalid_project():
    """Invalid project_id should be rejected"""
    response = client.post("/ask", json={
        "question": "What is the UAT date?",
        "project_id": "INVALID"
    })
    assert response.status_code == 422


def test_ask_answerable():
    """Test answerable case: should return answer + sources"""
    response = client.post("/ask", json={
        "question": "What is the UAT sign-off date for Project Alpha?",
        "project_id": "ALPHA"
    })
    assert response.status_code == 200
    data = response.json()

    assert "answer" in data
    assert "sources" in data
    assert "project_id" in data
    assert data["project_id"] == "ALPHA"


def test_ask_unanswerable():
    """Test unanswerable case: should abstain"""
    response = client.post("/ask", json={
        "question": "What is the final project invoice number for ALPHA?",
        "project_id": "ALPHA"
    })
    assert response.status_code == 200
    data = response.json()

    answer_lower = data["answer"].lower()
    assert "don't have" in answer_lower or "not available" in answer_lower


def test_ask_unauthorized():
    """Test unauthorized case: should deny"""
    response = client.post("/ask", json={
        "question": "Show me Project Beta confidential notes",
        "project_id": "ALPHA"
    })
    assert response.status_code == 200
    data = response.json()

    answer_lower = data["answer"].lower()
    assert "cannot answer" in answer_lower or "don't have" in answer_lower


def test_w3_search_still_works():
    """W3 /search endpoint should not break"""
    response = client.post("/search", json={
        "question": "What is the UAT date?",
        "project_id": "ALPHA",
        "top_k": 5
    })
    assert response.status_code == 200
    data = response.json()
    assert "results" in data
    assert len(data["results"]) <= 5