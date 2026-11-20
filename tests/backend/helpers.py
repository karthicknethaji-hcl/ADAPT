"""Shared test helpers. Test data is synthetic: the key below is a fake sentinel, not a real key."""

from typing import Any

from app.config import Settings

SENTINEL_KEY = "sk-ant-test-SENTINEL-0123456789"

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
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_PROFILE",
)


def make_settings(**overrides: Any) -> Settings:
    """Settings built from explicit values only. The real .env file is never read."""
    return Settings(_env_file=None, **overrides)
