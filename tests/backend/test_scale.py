"""Stories: D4 (roles and RACI at BASF scale), H1 and H2 (Home with many initiatives), L1 and L2
(Deliverables and Download All), S-F2 (counts equal stored data); spec 05 "Scale", spec 09 section
4.1 (M9). A synthetic initiative at three times the size of the reference data is read through the
real app, and each read is timed against the budgets of the M9 brief. THE BUDGETS ARE ENGINEERING
BUDGETS [P], NOT REQUIREMENTS: a read route under 1 s; Download All under 30 s. Timings are of this
computer; they decide nothing about another one. Everything here is synthetic."""

import importlib
import os
import sys
import time
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.backend.helpers import loopback_client

REPO_ROOT = Path(__file__).resolve().parents[2]
READ_BUDGET_SECONDS = 1.0  # [P]
DOWNLOAD_ALL_BUDGET_SECONDS = 30.0  # [P]
READS = (
    "frame",
    "discover",
    "discover/roles",
    "discover/coverage",
    "discover/gaps",
    "design",
    "overview",
    "deliverables",
    "decide",
    "deliver",
)


@pytest.fixture(scope="module")
def generator() -> ModuleType:
    folder = REPO_ROOT / "scripts" / "dev"
    sys.path.insert(0, str(folder))
    try:
        return importlib.import_module("seed_scale_initiative")
    finally:
        sys.path.remove(str(folder))


def _age_every_file(folder: Path) -> None:
    """The repository does not reuse a file written in the last two seconds; make them all old."""
    old = time.time() - 60
    for path in folder.rglob("*.json"):
        os.utime(path, (old, old))


def _client(data_dir: Path) -> TestClient:
    settings = Settings(_env_file=None, data_dir=data_dir, prompt_dir=REPO_ROOT / "prompts")
    return loopback_client(create_app(settings, load_reference=False))


# --- the generator itself: part of the ordinary gate --------------------------------------------


def _listing(folder: Path) -> list[tuple[str, int]]:
    """What is in a folder, as names and modified times: a write would change it."""
    if not folder.exists():
        return []
    return sorted((p.name, p.stat().st_mtime_ns) for p in folder.rglob("*"))


def test_S_F6_the_generator_refuses_the_apps_data_folder_and_writes_nothing(
    generator: ModuleType, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = tmp_path / "real"
    (real / "initiatives").mkdir(parents=True)
    monkeypatch.setenv("DATA_DIR", str(real))
    before = {folder: _listing(folder) for folder in (REPO_ROOT / "data", real)}
    for target in (REPO_ROOT / "data", real, real / "inside"):
        assert generator.main(["--target", str(target)], env_file=None) == 2
    assert {folder: _listing(folder) for folder in before} == before  # nothing was written
    assert not (real / "inside").exists()


def test_FND07_everything_the_generator_writes_is_synthetic_and_never_reference(
    generator: ModuleType, tmp_path: Path
) -> None:
    made = generator.seed_scale(tmp_path / "scale", 1, 2)
    client = _client(tmp_path / "scale")
    entries = client.get("/api/initiatives").json()["initiatives"]
    assert len(entries) == 3 and {e["badge"] for e in entries} == {"synthetic"}
    assert made["counts"]["roles"] == 24 and made["counts"]["rows"] == 111


def test_S_F2_what_the_generator_wrote_equals_what_the_app_reads(
    generator: ModuleType, tmp_path: Path
) -> None:
    made = generator.seed_scale(tmp_path / "scale", 2, 0)
    _age_every_file(tmp_path / "scale")
    roles: dict[str, Any] = (
        _client(tmp_path / "scale")
        .get(f"/api/initiatives/{made['initiative_id']}/discover/roles")
        .json()
    )
    assert len(roles["roles"]) == made["counts"]["roles"] == 48
    assert len(roles["rows"]) == made["counts"]["rows"] == 222
    assert len(roles["rules"]) == made["counts"]["rules"] == 1136


# --- the scale tests: budgets [P] ---------------------------------------------------------------


@pytest.mark.scale
def test_D4_every_read_of_an_initiative_at_three_times_the_reference_size_is_under_a_second(
    generator: ModuleType, tmp_path: Path
) -> None:
    made = generator.seed_scale(tmp_path / "scale", 3, 0)  # 72 roles, 333 rows, 1,704 rules
    _age_every_file(tmp_path / "scale")
    client = _client(tmp_path / "scale")
    initiative_id = made["initiative_id"]
    slow: list[str] = []
    for tail in READS:
        times = []
        for _ in range(3):  # the best of three: another program on this computer can steal a read
            started = time.perf_counter()
            response = client.get(f"/api/initiatives/{initiative_id}/{tail}")
            times.append(time.perf_counter() - started)
            assert response.status_code == 200, (tail, response.status_code)
        if min(times) > READ_BUDGET_SECONDS:
            slow.append(f"{tail}: best of three {min(times):.2f} s")
    assert slow == []


@pytest.mark.scale
def test_H1_home_with_two_hundred_initiatives_reads_in_under_a_second(
    generator: ModuleType, tmp_path: Path
) -> None:
    generator.seed_scale(tmp_path / "many", 1, 200)
    _age_every_file(tmp_path / "many")
    client = _client(tmp_path / "many")
    client.get("/api/initiatives")
    times = []
    for _ in range(3):  # the best of three, as for the other reads
        started = time.perf_counter()
        response = client.get("/api/initiatives")
        times.append(time.perf_counter() - started)
    elapsed = min(times)
    assert response.status_code == 200 and len(response.json()["initiatives"]) == 201
    assert elapsed < READ_BUDGET_SECONDS, f"Home read took {elapsed:.2f} s"


@pytest.mark.scale
def test_L1_download_all_at_three_times_the_reference_size_is_under_thirty_seconds(
    generator: ModuleType, tmp_path: Path
) -> None:
    made = generator.seed_scale(tmp_path / "scale", 3, 0)
    _age_every_file(tmp_path / "scale")
    client = _client(tmp_path / "scale")
    started = time.perf_counter()
    response = client.get(f"/api/initiatives/{made['initiative_id']}/deliverables/download-all")
    elapsed = time.perf_counter() - started
    assert response.status_code == 200 and response.content[:2] == b"PK"
    assert elapsed < DOWNLOAD_ALL_BUDGET_SECONDS, f"Download All took {elapsed:.1f} s"
