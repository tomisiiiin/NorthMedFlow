"""
Tests for the admin login endpoint and the admin-only protection on the
other routers. Uses its own known test credentials (monkeypatched onto
app.auth, not read from .env) so this suite is deterministic and doesn't
depend on whatever real admin password is configured locally.
"""

import bcrypt
import pytest
from fastapi.testclient import TestClient

from app import auth as auth_module
from app.database import get_db
from app.main import app

TEST_USERNAME = "test-admin"
TEST_PASSWORD = "correct-horse-battery-staple"


@pytest.fixture
def auth_client(monkeypatch, testing_session_local):
    """
    A TestClient with real admin credentials configured (auth NOT bypassed,
    unlike the shared `client` fixture) and the database swapped for the
    in-memory SQLite one from conftest.py, so this suite doesn't depend on
    a real DATABASE_URL being configured locally.
    """
    password_hash = bcrypt.hashpw(TEST_PASSWORD.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    monkeypatch.setattr(auth_module, "ADMIN_USERNAME", TEST_USERNAME)
    monkeypatch.setattr(auth_module, "ADMIN_PASSWORD_HASH", password_hash)
    monkeypatch.setattr(auth_module, "JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

    def override_get_db():
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_login_with_correct_credentials_returns_a_token(auth_client):
    response = auth_client.post(
        "/auth/login",
        json={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert len(body["access_token"]) > 0


def test_login_with_wrong_password_is_rejected(auth_client):
    response = auth_client.post(
        "/auth/login",
        json={"username": TEST_USERNAME, "password": "wrong-password"},
    )

    assert response.status_code == 401


def test_login_with_unknown_username_is_rejected(auth_client):
    response = auth_client.post(
        "/auth/login",
        json={"username": "someone-else", "password": TEST_PASSWORD},
    )

    assert response.status_code == 401


def test_protected_endpoint_without_a_token_is_rejected(auth_client):
    """
    No Authorization header at all - FastAPI's HTTPBearer rejects this
    itself (403, before our own code ever runs), distinct from the 401 we
    raise for a present-but-invalid token below.
    """
    response = auth_client.get("/communities/")

    assert response.status_code == 403


def test_protected_endpoint_with_an_invalid_token_is_rejected(auth_client):
    response = auth_client.get(
        "/communities/",
        headers={"Authorization": "Bearer not-a-real-token"},
    )

    assert response.status_code == 401


def test_protected_endpoint_with_a_valid_token_is_allowed(auth_client):
    login_response = auth_client.post(
        "/auth/login",
        json={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )
    token = login_response.json()["access_token"]

    response = auth_client.get(
        "/communities/",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
