import pytest
from fastapi.testclient import TestClient

from app import auth_store, main
from app.passwords import hash_password, verify_password


@pytest.fixture
def staging(monkeypatch):
    monkeypatch.setenv("DELIVERY_MODE", "staging")
    monkeypatch.setenv("W7_ACCOUNTS_JSON", "[]")


def test_password_hash_roundtrip():
    encoded = hash_password("training-password-1")
    assert verify_password("training-password-1", encoded)
    assert not verify_password("wrong", encoded)


def test_sign_in_unknown_user_returns_401(staging, monkeypatch):
    from fastapi import HTTPException

    def denied(_u, _p):
        raise HTTPException(status_code=401, detail="invalid_credentials")

    monkeypatch.setattr(auth_store, "sign_in_with_password", denied)
    client = TestClient(main.app)
    assert client.post("/auth/sign-in", json={"username": "nobody", "password": "x" * 8}).status_code == 401


def test_sign_in_validation_rejects_short_password(staging):
    client = TestClient(main.app)
    response = client.post("/auth/sign-in", json={"username": "alpha", "password": "short"})
    assert response.status_code == 422 and response.json()["detail"] == "invalid_request"


def test_sign_in_issues_token(staging, monkeypatch):
    from app.report_auth import ReportActor

    monkeypatch.setattr(
        auth_store,
        "sign_in_with_password",
        lambda _u, _p: (ReportActor("ALPHA", "member", "alpha-author", ()), "s" * 32),
    )
    client = TestClient(main.app)
    response = client.post(
        "/auth/sign-in",
        json={"username": "alpha-author", "password": "training-password-1"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["project_id"] == "ALPHA" and body["role"] == "member"
    assert len(body["access_token"]) >= 32