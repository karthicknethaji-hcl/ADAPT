"""Scaffold tests for the API skeleton. They carry no story ID: no story covers the health route."""

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import ConfigError
from app.main import create_app
from tests.backend.helpers import make_settings


def test_U3_the_app_refuses_to_start_on_a_non_loopback_host_and_says_why(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The real start path: create_app() with no settings loads them itself.
    monkeypatch.setenv("APP_HOST", "0.0.0.0")
    with pytest.raises(ConfigError) as caught:
        create_app()
    assert "no authentication" in str(caught.value)


def test_scaffold_the_default_app_is_built_once_and_not_at_import() -> None:
    main._default_app.cache_clear()
    assert main.app is main.app
    with pytest.raises(AttributeError):
        _ = main.no_such_attribute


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
