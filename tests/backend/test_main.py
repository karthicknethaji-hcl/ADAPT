"""Scaffold tests for the API skeleton. They carry no story ID: no story covers the health route."""

from pathlib import Path

import pytest

from app import main
from app.config import ConfigError
from app.main import create_app
from tests.backend.helpers import loopback_client, make_settings


def test_U3_the_app_refuses_to_start_on_a_non_loopback_host_and_says_why(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The real start path: create_app() with no settings loads them itself.
    monkeypatch.setenv("APP_HOST", "0.0.0.0")
    with pytest.raises(ConfigError) as caught:
        create_app()
    assert "no authentication" in str(caught.value)


def test_U3_the_uvicorn_entry_point_refuses_a_non_loopback_host_too(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # `uvicorn app.main:app` reads the module attribute, the one path that reads config.ENV_FILE
    # (conftest points that at a file that does not exist). The host here comes from APP_HOST.
    main._entry_point_app.cache_clear()
    monkeypatch.setenv("APP_HOST", "0.0.0.0")
    with pytest.raises(ConfigError) as caught:
        _ = main.app
    assert "no authentication" in str(caught.value)
    main._entry_point_app.cache_clear()


def test_L5_create_app_with_no_settings_never_opens_an_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # A .env in the working directory, and the tripwire on for the real one: neither is read.
    (tmp_path / ".env").write_text("FRONTEND_ORIGIN=http://from-a-dotenv:1\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    client = loopback_client(create_app())
    response = client.get("/api/health", headers={"Origin": "http://from-a-dotenv:1"})
    assert "access-control-allow-origin" not in response.headers


def test_scaffold_the_default_app_is_built_once_and_not_at_import() -> None:
    main._entry_point_app.cache_clear()
    assert main.app is main.app
    with pytest.raises(AttributeError):
        _ = main.no_such_attribute


def test_scaffold_health_returns_ok() -> None:
    client = loopback_client(create_app(make_settings()))
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_scaffold_cors_allows_only_the_configured_frontend_origin() -> None:
    client = loopback_client(create_app(make_settings(frontend_origin="http://localhost:5173")))
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.get("/api/health", headers={"Origin": "http://other.example"})
    assert "access-control-allow-origin" not in other.headers


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_USR05_the_interactive_docs_are_off_because_they_load_scripts_from_a_cdn(
    path: str,
) -> None:
    assert loopback_client(create_app(make_settings())).get(path).status_code == 404
