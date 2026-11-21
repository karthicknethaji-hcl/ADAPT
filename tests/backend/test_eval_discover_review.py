"""Stories: V4 and R1 (M5 review, finding 13b): the committed evaluation report never carries the
Windows account name. A path under a profile folder is written with <user> in its place, by the
script that writes the report, so a rerun does the same as the committed report. Everything is
synthetic; no test here reaches the network."""

import importlib
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "eval"
REPORT = Path(__file__).resolve().parents[2] / "docs" / "checks" / "M5-synthetic-evaluation.md"


@pytest.fixture(scope="module")
def eval_report() -> object:
    sys.path.insert(0, str(SCRIPTS))
    try:
        return importlib.import_module("eval_report")
    finally:
        sys.path.remove(str(SCRIPTS))


def test_V4_the_account_name_in_a_windows_profile_path_is_replaced(eval_report: object) -> None:
    anonymise = eval_report.anonymise_path  # type: ignore[attr-defined]
    got = anonymise("C:\\Users\\jane.doe\\AppData\\Local\\Temp\\blueprint-eval-abc")
    assert got == "C:\\Users\\<user>\\AppData\\Local\\Temp\\blueprint-eval-abc"
    assert anonymise("c:/users/Jane/AppData/x") == "c:/users/<user>/AppData/x"
    assert anonymise("/home/jane/tmp/blueprint-eval-abc") == "/home/<user>/tmp/blueprint-eval-abc"


def test_V4_a_path_outside_a_profile_folder_is_left_as_it_is(eval_report: object) -> None:
    anonymise = eval_report.anonymise_path  # type: ignore[attr-defined]
    for path in ("D:\\work\\blueprint-eval-abc", "/tmp/blueprint-eval-abc", "relative\\folder"):
        assert anonymise(path) == path


def test_V4_the_run_section_of_the_report_writes_both_paths_without_the_account_name(
    eval_report: object,
) -> None:
    anonymise = eval_report.anonymise_path  # type: ignore[attr-defined]
    for given in (
        "C:\\Users\\jane.doe\\AppData\\Local\\Temp\\blueprint-eval-x",
        "C:\\Users\\jane.doe\\AppData\\Local\\Temp\\blueprint-eval-x\\repository\\run.json",
    ):
        assert "jane" not in anonymise(given) and "<user>" in anonymise(given)


def test_V4_the_committed_report_names_no_windows_account() -> None:
    text = REPORT.read_text(encoding="utf-8")
    assert "<user>" in text
    for line in text.splitlines():
        if "\\Users\\" in line:
            assert "\\Users\\<user>\\" in line, line
