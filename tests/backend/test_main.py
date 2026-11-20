"""Scaffold tests for the API skeleton. They carry no story ID: no story covers the health route."""

from fastapi.testclient import TestClient

from app.main import create_app
from tests.backend.helpers import make_settings


def test_scaffold_health_returns_ok() -> None:
    client = TestClient(create_app(make_settings()))
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_scaffold_cors_allows_only_the_configured_frontend_origin() -> None:
    client = TestClient(create_app(make_settings(frontend_origin="http://localhost:5173")))
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.get("/api/health", headers={"Origin": "http://other.example"})
    assert "access-control-allow-origin" not in other.headers
