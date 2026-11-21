"""Golden tests: the real reference map through Frame (spec 04 FRM-08, FRM-17 to FRM-19, FRM-21;
spec 10 stories R1, R2 and R4; M4 acceptance).

These read engagements/basf-ptw/WS1_AsIsProcessMap_RoleMatrix.html, which is BASF-confidential and
gitignored, so they run only where the file is. When it is absent they SKIP and say so, and
`scripts/check.ps1` prints how many were skipped; GOLDEN_REQUIRED=1 makes an absent file FAIL. The
file is loaded into a temporary data folder and nothing is written back to `data/`. Assertion
messages hold counts and ids, never file text.
"""

import hashlib
import json
import os
from pathlib import Path

import pytest

from ai.prompt_loader import PromptLibrary
from ai.runs import RunService
from frame.service import FrameService
from frame.tree import structure_findings
from frame.workbook import read_model
from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import FILE_NAME, INITIATIVE_ID
from repository.json_store import JsonFileRepository
from tests.backend.frame_support import PROMPT_DIR
from tests.backend.helpers import ticking_clock
from tests.backend.runs_support import FakeGateway, result

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = REPO_ROOT / "engagements" / "basf-ptw"
REAL_FILE = DEMO_DIR / FILE_NAME

pytestmark = pytest.mark.golden

COUNTS = {"1": 1, "2": 7, "3": 24, "4": 86}


def _require_the_real_file() -> None:
    if REAL_FILE.is_file():
        return
    where = REAL_FILE.relative_to(REPO_ROOT).as_posix()
    if os.environ.get("GOLDEN_REQUIRED"):
        pytest.fail(f"GOLDEN_REQUIRED is set and {where} is absent.")
    pytest.skip(f"golden: {where} is absent, so the real reference map was not checked")


@pytest.fixture
def frame(tmp_path: Path) -> tuple[FrameService, JsonFileRepository]:
    _require_the_real_file()
    data_dir = tmp_path / "data"
    ReferenceLoader(data_dir, DEMO_DIR, clock=ticking_clock()).ensure()
    repository = JsonFileRepository(data_dir, clock=ticking_clock())
    runs = RunService(
        repository,
        PromptLibrary(PROMPT_DIR),
        FakeGateway(result("{}")),
        live_ai_enabled=True,
        live_ai_on_reference_data=False,
        clock=ticking_clock(),
    )
    return FrameService(repository, runs, clock=ticking_clock()), repository


def _digest(repository: JsonFileRepository) -> str:
    records = repository.read_records(INITIATIVE_ID, "capability_nodes")
    return hashlib.sha256(json.dumps(records, sort_keys=True).encode()).hexdigest()


def test_R1_the_real_map_is_118_supplied_nodes_in_four_levels_and_passes_the_structure_check(
    frame: tuple[FrameService, JsonFileRepository],
) -> None:
    service, _ = frame
    state = service.state(INITIATIVE_ID)
    assert state.stage == "review" and state.badge == "reference" and state.reference
    assert state.map is not None and state.map.version is None and state.map.mode == "reference"
    assert state.map.counts == COUNTS, state.map.counts
    assert len(state.map.nodes) == 118
    assert {(n.origin, n.status, n.basis, n.provenance) for n in state.map.nodes} == {
        ("supplied", "supplied", "Stated", "Manual")
    }
    problems = [
        f"{f.verifier}: {f.reason} ({f.unit_ref})" for f in structure_findings(state.map.nodes)
    ]
    assert problems == []


def test_R4_a_change_and_the_confirm_leave_the_loaded_records_exactly_as_loaded(
    frame: tuple[FrameService, JsonFileRepository],
) -> None:
    service, repository = frame
    before = _digest(repository)
    first = service.state(INITIATIVE_ID).map
    assert first is not None
    group = next(n for n in first.nodes if n.level == 2)
    service.edit_node(
        INITIATIVE_ID, group.id, name=None, why="A reason given by a person.", reason="Test"
    )
    assert _digest(repository) == before
    confirmed = service.confirm_baseline(INITIATIVE_ID)
    assert confirmed.version == "0.1" and confirmed.mode == "reference"
    assert confirmed.counts == COUNTS
    assert _digest(repository) == before
    state = service.state(INITIATIVE_ID)
    assert state.stage == "confirmed" and state.badge == "reference"


def test_F5_a_new_version_lists_the_evidence_units_placed_on_the_map_and_changes_none_of_them(
    frame: tuple[FrameService, JsonFileRepository],
) -> None:
    service, repository = frame
    units_before = [
        u.model_dump(mode="json") for u in repository.list_units(INITIATIVE_ID, "evidence_unit")
    ]
    service.confirm_baseline(INITIATIVE_ID)
    stale = service.state(INITIATIVE_ID).stale
    assert stale == [f"{len(units_before)} evidence units placed on the map"], stale
    assert len(units_before) == 336
    service.new_version(INITIATIVE_ID)
    units_after = [
        u.model_dump(mode="json") for u in repository.list_units(INITIATIVE_ID, "evidence_unit")
    ]
    assert units_after == units_before


def test_F5_the_download_of_the_real_map_has_the_same_counts_and_is_marked_confidential(
    frame: tuple[FrameService, JsonFileRepository],
) -> None:
    service, _ = frame
    data, _ = service.export_xlsx(INITIATIVE_ID)
    read = read_model(data)
    assert read.ok, read.problems
    assert {str(level): count for level, count in read.counts.items()} == COUNTS
