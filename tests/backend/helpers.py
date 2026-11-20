"""Shared test helpers. Test data is synthetic: the key below is a fake sentinel, not a real key."""

from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings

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


def make_settings(**overrides: Any) -> Settings:
    """Settings built from explicit values only. The real .env file is never read."""
    return Settings(_env_file=None, **overrides)


def loopback_client(application: FastAPI) -> TestClient:
    """A test client that the loopback guard accepts: a loopback address and Host localhost."""
    return TestClient(application, base_url="http://localhost", client=LOOPBACK_CLIENT)
