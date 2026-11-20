"""Config tests. Stories: A1 (AIS-02, AIS-04) and U3 (USR-05, config layer only)."""

from pathlib import Path

import pytest

from app.config import REPO_ROOT, ConfigError, load_settings
from tests.backend.helpers import SENTINEL_KEY, make_settings


def test_U3_loopback_host_is_accepted() -> None:
    assert load_settings(env_file=None).app_host == "127.0.0.1"


@pytest.mark.parametrize("host", ["0.0.0.0", "localhost", "192.168.1.20", "::1"])
def test_U3_any_other_host_is_refused_and_says_there_is_no_authentication(
    monkeypatch: pytest.MonkeyPatch, host: str
) -> None:
    monkeypatch.setenv("APP_HOST", host)
    with pytest.raises(ConfigError) as caught:
        load_settings(env_file=None)
    assert "APP_HOST" in str(caught.value)
    assert "no authentication" in str(caught.value)


def test_A1_unset_values_stay_unset_and_live_ai_fails_closed() -> None:
    settings = load_settings(env_file=None)
    assert settings.anthropic_api_key is None
    assert settings.anthropic_model_chat is None
    assert settings.anthropic_org_label is None
    assert settings.anthropic_key_alias is None
    assert settings.training_use_blocked_confirmed is None
    assert settings.live_ai_enabled is False


def test_A1_empty_values_count_as_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRAINING_USE_BLOCKED_CONFIRMED", "")
    monkeypatch.setenv("ANTHROPIC_ORG_LABEL", "")
    settings = load_settings(env_file=None)
    assert settings.training_use_blocked_confirmed is None
    assert settings.anthropic_org_label is None


def test_A1_values_are_read_from_the_env_file(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                f"ANTHROPIC_API_KEY={SENTINEL_KEY}",
                "ANTHROPIC_MODEL_CHAT=model-chat-test",
                "ANTHROPIC_TIMEOUT_SECONDS_CHAT=45",
                "LIVE_AI_ENABLED=true",
                "TRAINING_USE_BLOCKED_CONFIRMED=",
                "",
            ]
        ),
        encoding="utf-8",
    )
    settings = load_settings(env_file=env_file)
    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == SENTINEL_KEY
    assert settings.anthropic_model_chat == "model-chat-test"
    assert settings.anthropic_timeout_seconds_chat == 45
    assert settings.live_ai_enabled is True
    assert settings.training_use_blocked_confirmed is None


def test_A1_key_never_shows_in_repr_str_or_dump() -> None:
    settings = make_settings(anthropic_api_key=SENTINEL_KEY)
    for text in (
        repr(settings),
        str(settings),
        settings.model_dump_json(),
        str(settings.model_dump()),
    ):
        assert SENTINEL_KEY not in text


def test_A1_config_error_names_the_variable_and_never_a_value(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY)
    monkeypatch.setenv("ANTHROPIC_MAX_RETRIES", "not-a-number")
    with pytest.raises(ConfigError) as caught:
        load_settings(env_file=None)
    text = str(caught.value) + repr(caught.value)
    assert "ANTHROPIC_MAX_RETRIES" in text
    assert SENTINEL_KEY not in text
    assert "not-a-number" not in text
    assert caught.value.__suppress_context__  # the pydantic error, which repeats inputs, is hidden


def test_A1_relative_paths_resolve_against_the_repo_root_not_the_working_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    settings = load_settings(env_file=None)
    assert settings.data_dir == REPO_ROOT / "data"
    assert settings.prompt_dir == REPO_ROOT / "prompts"
    assert settings.llm_call_log == REPO_ROOT / "data" / "logs" / "llm_calls.jsonl"
    monkeypatch.setenv("DATA_DIR", "./elsewhere")
    assert load_settings(env_file=None).data_dir == REPO_ROOT / "elsewhere"


def test_A1_absolute_paths_are_kept(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LLM_CALL_LOG", str(tmp_path / "calls.jsonl"))
    assert load_settings(env_file=None).llm_call_log == tmp_path / "calls.jsonl"
