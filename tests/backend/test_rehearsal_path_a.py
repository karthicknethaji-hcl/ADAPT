"""Stories: A1 to A6 (AIS-13, AIS-14), S-F6 (M9 rehearsal of Path A). The offline rehearsal makes no
model call: every model step must refuse in plain words and name what was kept; and the script
refuses to work in the app's data folder. Synthetic input only; no network."""

import importlib
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def script() -> ModuleType:
    folder = REPO_ROOT / "scripts" / "eval"
    sys.path.insert(0, str(folder))
    try:
        return importlib.import_module("rehearse_path_a")
    finally:
        sys.path.remove(str(folder))


def test_S_F6_the_rehearsal_refuses_the_apps_data_folder(
    script: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    assert script.main(["--data", str(REPO_ROOT / "data"), "--offline"], env_file=None) == 2
    assert "Refused" in capsys.readouterr().err


def test_A1_offline_every_model_step_refuses_in_plain_words_and_nothing_is_called(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = script.main(["--data", str(tmp_path / "rehearsal"), "--offline"], env_file=None)
    out = capsys.readouterr().out
    assert code == 0, out
    assert "Live AI is switched off" in out and "No run was started" in out
    assert "Calls recorded in the rehearsal call log: 0." in out
    assert "not as expected" not in out


def test_AIS14_the_live_flag_without_a_switch_in_the_settings_makes_no_call(
    script: ModuleType, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = script.main(["--data", str(tmp_path / "rehearsal"), "--live"], env_file=None)
    assert code == 2
    assert "switched off" in capsys.readouterr().err
