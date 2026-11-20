"""Config tests. Stories: A1 (AIS-02, AIS-04) and U3 (USR-05, config layer only)."""

from pathlib import Path

import pytest

from app import config
from app.config import (
    REPO_ROOT,
    ConfigError,
    Settings,
    describe_key_source,
    load_settings,
)
from tests.backend.helpers import ENV_NAMES, SENTINEL_KEY, make_settings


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


def test_A1_the_env_file_wins_over_the_process_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Review finding M6: a key already set in the shell must not replace the key in the file
    # while the org label still comes from the file.
    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_API_KEY=FILE-KEY\nANTHROPIC_ORG_LABEL=file-org\n", "utf-8")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "AMBIENT-KEY")
    settings = load_settings(env_file=env_file)
    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == "FILE-KEY"
    assert settings.anthropic_org_label == "file-org"


def test_A1_the_process_environment_fills_in_what_the_file_lacks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_ORG_LABEL=file-org\n", encoding="utf-8")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "AMBIENT-KEY")
    settings = load_settings(env_file=env_file)
    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == "AMBIENT-KEY"


def test_A1_the_key_source_is_named_and_the_key_never_shown(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env"
    assert describe_key_source(load_settings(env_file=env_file), env_file) == "not set"

    monkeypatch.setenv("ANTHROPIC_API_KEY", "AMBIENT-KEY")
    from_env = describe_key_source(load_settings(env_file=env_file), env_file)
    assert from_env == "the process environment"

    env_file.write_text("ANTHROPIC_API_KEY=FILE-KEY\n", encoding="utf-8")
    from_file = describe_key_source(load_settings(env_file=env_file), env_file)
    assert from_file == "the environment file"  # a name only: the helper never sees the key text


def test_A1_a_key_with_a_trailing_newline_is_cleaned(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL_KEY + "\r\n")
    settings = load_settings(env_file=None)
    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == SENTINEL_KEY


@pytest.mark.parametrize(
    "bad", ["sk-ant-\x07-inside", "sk-ant-with space", "sk-ant-\ttab-inside", "sk-ént"]
)
def test_A1_a_key_with_a_control_character_or_space_is_refused_without_echoing_it(
    monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    # Review finding M1: such a key can reach an error message in an escaped form that the
    # exact-text redaction does not recognise, so it is refused up front.
    monkeypatch.setenv("ANTHROPIC_API_KEY", bad)
    with pytest.raises(ConfigError) as caught:
        load_settings(env_file=None)
    text = str(caught.value)
    assert "ANTHROPIC_API_KEY" in text
    assert "sk-ant" not in text


def test_A1_an_env_file_saved_as_utf16_is_a_config_error_not_a_crash(tmp_path: Path) -> None:
    # Review finding L1: Windows PowerShell 5.1 writes UTF-16 when you redirect with >.
    env_file = tmp_path / ".env"
    env_file.write_bytes(f"ANTHROPIC_API_KEY={SENTINEL_KEY}\n".encode("utf-16"))
    with pytest.raises(ConfigError) as caught:
        load_settings(env_file=env_file)
    assert "UTF-8" in str(caught.value)
    assert SENTINEL_KEY not in str(caught.value)


def test_A1_an_env_file_saved_with_a_byte_order_mark_keeps_its_first_variable(
    tmp_path: Path,
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_bytes(b"\xef\xbb\xbfANTHROPIC_MODEL_CHAT=bom-model\n")
    assert load_settings(env_file=env_file).anthropic_model_chat == "bom-model"


def test_A1_nothing_reads_an_env_file_unless_it_is_given_one(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Review finding L5: a default Settings() or load_settings() must not open a .env by accident.
    (tmp_path / ".env").write_text("ANTHROPIC_MODEL_CHAT=from-a-dotenv-in-cwd\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert Settings().anthropic_model_chat is None
    assert load_settings().anthropic_model_chat is None


def test_scaffold_tests_never_point_at_the_real_env_file() -> None:
    assert config.ENV_FILE != REPO_ROOT / ".env"
    assert not config.ENV_FILE.exists()


def test_scaffold_the_test_environment_list_covers_every_setting() -> None:
    assert {name.upper() for name in Settings.model_fields} <= set(ENV_NAMES)
