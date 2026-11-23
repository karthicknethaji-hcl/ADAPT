"""Stories: S-F6 and U3 (FND-14, USR-05), M9 rehearsal on a copy. DATA_DIR_OVERRIDE points the
app at another data folder and nothing in `.env` can undo it, which DATA_DIR in the environment
cannot do (the environment file is read first). The call log moves with the data. Synthetic
settings only."""

from pathlib import Path

import pytest

from app import config
from app.config import DATA_DIR_OVERRIDE_VARIABLE, REPO_ROOT, load_settings


def _env_file(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "test.env"
    path.write_text(text, encoding="utf-8")
    return path


def test_S_F6_without_the_override_the_data_folder_is_the_one_in_the_settings(
    tmp_path: Path,
) -> None:
    settings = load_settings(_env_file(tmp_path, "DATA_DIR=./data\n"))
    assert settings.data_dir == REPO_ROOT / "data"


def test_S_F6_the_override_beats_a_data_dir_in_the_env_file_and_in_the_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copy = tmp_path / "rehearsal-copy"
    monkeypatch.setenv(DATA_DIR_OVERRIDE_VARIABLE, str(copy))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "from-environment"))
    settings = load_settings(_env_file(tmp_path, "DATA_DIR=./data\n"))
    assert settings.data_dir == copy


def test_S_F6_the_call_log_moves_with_the_data_so_a_rehearsal_never_writes_the_real_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    copy = tmp_path / "rehearsal-copy"
    monkeypatch.setenv(DATA_DIR_OVERRIDE_VARIABLE, str(copy))
    settings = load_settings(_env_file(tmp_path, "LLM_CALL_LOG=./data/logs/llm_calls.jsonl\n"))
    assert settings.llm_call_log == copy / "logs" / "llm_calls.jsonl"


def test_S_F6_a_relative_override_is_relative_to_the_repository_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(DATA_DIR_OVERRIDE_VARIABLE, "somewhere/else")
    assert load_settings(_env_file(tmp_path, "")).data_dir == REPO_ROOT / "somewhere" / "else"


def test_S_F6_an_empty_override_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(DATA_DIR_OVERRIDE_VARIABLE, "   ")
    settings = load_settings(_env_file(tmp_path, "DATA_DIR=./data\n"))
    assert settings.data_dir == REPO_ROOT / "data"


def test_U3_the_override_does_not_loosen_the_loopback_rule(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(DATA_DIR_OVERRIDE_VARIABLE, str(tmp_path / "copy"))
    with pytest.raises(config.ConfigError):
        load_settings(_env_file(tmp_path, "APP_HOST=0.0.0.0\n"))


def test_S_F6_configured_data_dir_honours_the_override_and_can_ignore_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tools that ask 'which folder is the app on' see the override; the dev scripts that must
    refuse the REAL folder ask with honour_override=False and still get the real one."""
    from app.config import configured_data_dir

    env = _env_file(tmp_path, "DATA_DIR=./data\n")
    copy = tmp_path / "copy"
    monkeypatch.setenv(DATA_DIR_OVERRIDE_VARIABLE, str(copy))
    assert configured_data_dir(env) == copy
    assert configured_data_dir(env, honour_override=False) == REPO_ROOT / "data"
