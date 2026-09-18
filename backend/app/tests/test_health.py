"""
First test in the project - deliberately trivial, to prove the test setup
itself works before we write anything that matters.

TestClient (from fastapi.testclient, built on httpx) lets us call our API
in-process, no real server/network needed - fast and reliable for CI.
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_check_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "northmedflow-backend"}
