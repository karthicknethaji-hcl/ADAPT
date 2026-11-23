"""Shared test helpers. Test data is synthetic: the key below is a fake sentinel, not a real key."""

import itertools
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from repository.clock import Clock
from repository.models import Unit

SENTINEL_KEY = "sk-ant-test-SENTINEL-0123456789"

# What a browser on this computer looks like to the loopback guard: a loopback client address
# and a Host header of localhost. Starlette's own defaults (testclient, testserver) are refused.
LOOPBACK_CLIENT = ("127.0.0.1", 50000)

# Every variable the code reads, plus the ambient ones the SDK would also read. Tests start from
# an empty environment so they never depend on this machine's real settings.
ENV_NAMES = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_MODEL_GENERATE",
    "ANTHROPIC_MODEL_EXTRACT",
    "ANTHROPIC_MODEL_CHAT",
    "ANTHROPIC_TIMEOUT_SECONDS_GENERATE",
    "ANTHROPIC_TIMEOUT_SECONDS_EXTRACT",
    "ANTHROPIC_TIMEOUT_SECONDS_CHAT",
    "ANTHROPIC_MAX_RETRIES",
    "ANTHROPIC_RETRY_WAIT_MAX_SECONDS",
    "ANTHROPIC_PROXY",
    "ANTHROPIC_CA_BUNDLE",
    "ANTHROPIC_ORG_LABEL",
    "ANTHROPIC_KEY_ALIAS",
    "TRAINING_USE_BLOCKED_CONFIRMED",
    "APP_HOST",
    "APP_PORT",
    "FRONTEND_ORIGIN",
    "DATA_DIR",
    "PROMPT_DIR",
    "LLM_CALL_LOG",
    "DEMO_DATA_DIR",
    "LIVE_AI_ENABLED",
    "LIVE_AI_ON_REFERENCE_DATA",
    "LIVE_AI_ON_NON_SYNTHETIC_DATA",
    "EXTRACT_CONCURRENCY",
    "DISCOVER_CONCURRENCY",
    "DESIGN_CONCURRENCY",
    # Ambient variables the SDK or its HTTP library would also read.
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_PROFILE",
    "ANTHROPIC_CUSTOM_HEADERS",
    "ANTHROPIC_LOG",
    "ANTHROPIC_CONFIG_DIR",
    "ANTHROPIC_FEDERATION_RULE_ID",
    "ANTHROPIC_ORGANIZATION_ID",
    "ANTHROPIC_IDENTITY_TOKEN",
    "ANTHROPIC_IDENTITY_TOKEN_FILE",
    "ANTHROPIC_SERVICE_ACCOUNT_ID",
    "ANTHROPIC_WORKSPACE_ID",
    "HTTPS_PROXY",
    "HTTP_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
)


def loose(value: object) -> Any:
    """JSON read back from a store, for an assertion that indexes several keys deep. The type
    checker cannot follow a JsonValue that far, and the assertion says what is expected."""
    return value


def make_settings(**overrides: Any) -> Settings:
    """Settings built from explicit values only. The real .env file is never read."""
    return Settings(_env_file=None, **overrides)


def ticking_clock() -> Clock:
    """A clock that returns 2026-11-21T12:00:00.001Z, then .002Z, and so on. Deterministic."""
    ticks = itertools.count(1)

    def clock() -> str:
        tick = next(ticks)
        return f"2026-11-21T12:{tick // 60000:02d}:{tick // 1000 % 60:02d}.{tick % 1000:03d}Z"

    return clock


def sequential_ids() -> Callable[[], str]:
    """Initiative ids ini-00000001, ini-00000002, and so on."""
    numbers = itertools.count(1)
    return lambda: f"ini-{next(numbers):08x}"


def make_unit(**overrides: Any) -> Unit:
    """A synthetic unit. Nothing here is BASF text."""
    data: dict[str, Any] = {
        "id": "STEP-0001",
        "kind": "process_step",
        "label": "Synthetic step label",
        "source_id": "S1",
        "location": "p. 6",
        "excerpt": "synthetic quoted text",
        "basis": "Stated",
        "confidence": "High",
        "provenance": "Automated",
        "verification": "verified",
        "review": "not_reviewed",
        "phase": "discover",
        "version": 1,
        "links": [],
        "flags": [],
        "created_by": "prompt:p03.extract_steps@v1",
        "origin": "live",
        "reviewed_by": None,
        "reviewed_at": None,
        "history": [],
    }
    data.update(overrides)
    return Unit.from_json(data)


def loopback_client(application: FastAPI) -> TestClient:
    """A test client that the loopback guard accepts: a loopback address and Host localhost."""
    return TestClient(application, base_url="http://localhost", client=LOOPBACK_CLIENT)


def link_directory(link: Path, target: Path) -> bool:
    """A junction on Windows (needs no administrator rights), a symbolic link elsewhere."""
    if sys.platform == "win32":
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link), str(target)],
            capture_output=True,
            check=False,
        )
        return result.returncode == 0
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        return False
    return True
