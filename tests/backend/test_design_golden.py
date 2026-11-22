"""Golden tests (spec 09 4.1, M7 row; spec 06 DSV-08, DSV-16; spec 10 section 4, REF-07): Design and
validate on the real v0.8 file, compared with the recorded registers BY COUNTS AND IDS ONLY.

These read engagements/basf-ptw/, which is BASF-confidential and gitignored, so they run only where
it is. When absent they SKIP and say so; set GOLDEN_REQUIRED=1 and an absent file FAILS instead (the
sign-off run uses it). Assertion messages hold counts and ids, never file text. Nothing here is a
validation of any model output: M7a runs no model.
"""

import os
from pathlib import Path

import pytest

from design.documents import load_target_set
from design.service import DesignService
from discover.findings_service import FindingsService
from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import FILE_NAME, INITIATIVE_ID
from repository.json_store import JsonFileRepository
from tests.backend.helpers import ticking_clock

REPO_ROOT = Path(__file__).resolve().parents[2]
DEMO_DIR = REPO_ROOT / "engagements" / "basf-ptw"
REAL_FILE = DEMO_DIR / FILE_NAME

pytestmark = pytest.mark.golden


def _require_the_real_file() -> None:
    if REAL_FILE.is_file():
        return
    where = REAL_FILE.relative_to(REPO_ROOT).as_posix()
    if os.environ.get("GOLDEN_REQUIRED"):
        pytest.fail(f"GOLDEN_REQUIRED is set and {where} is absent.")
    pytest.skip(f"golden: {where} is absent, so the Design counts were not checked")


@pytest.fixture(scope="module")
def repository(tmp_path_factory: pytest.TempPathFactory) -> JsonFileRepository:
    _require_the_real_file()
    data_dir = tmp_path_factory.mktemp("golden-design") / "data"
    ReferenceLoader(data_dir, DEMO_DIR, clock=ticking_clock()).ensure()
    return JsonFileRepository(data_dir, clock=ticking_clock())


def test_V5_the_target_set_is_the_25_units_of_1c_and_no_as_is_unit(
    repository: JsonFileRepository,
) -> None:
    """REF-07: the 25 units of 1C stay in the target set; the 311 as-is units are not in it."""
    record = repository.get_initiative(INITIATIVE_ID)
    target = load_target_set(repository, record)
    assert len(target.units) == 25
    assert {unit.source_id for unit in target.units} == {"1C"}
    assert sorted(doc.id for doc in target.documents) == ["1C", "SWIFT"]
    as_is = [
        unit
        for unit in repository.list_units(INITIATIVE_ID, "evidence_unit")
        if unit.source_id not in {"1C", "SWIFT"}
    ]
    assert len(as_is) == 311


def test_V5_23_rules_make_23_requirements_with_no_recorded_disposition(
    repository: JsonFileRepository,
) -> None:
    findings = FindingsService(
        repository,
        ensure_editable=lambda _initiative: None,
        open_items_computed=lambda _initiative: [],
        clock=ticking_clock(),
    )
    rules = findings.roles(INITIATIVE_ID).rules
    assert len(rules) == 23
    for rule in rules:
        findings.send_to_requirements(INITIATIVE_ID, rule.id)
    service = DesignService(repository, runs=_NoRuns(), clock=ticking_clock())  # type: ignore[arg-type]
    state = service.state(INITIATIVE_ID)
    assert state.counts.requirements == 23 and state.counts.with_disposition == 0
    assert state.counts.not_recorded == 23
    flagged = sum(1 for rule in rules if rule.must_have == "Yes")
    assert state.counts.must_have_proposed == flagged
    assert sorted(state.counts.must_have_open) == sorted(
        line.req_id for line in state.lines if line.must_have == "proposed_yes"
    )
    assert all(line.rule_id for line in state.lines) and all(
        line.source_id and line.location for line in state.lines
    )


class _NoRuns:
    def has_active_run(self, _initiative_id: str) -> bool:
        return False

    def get(self, initiative_id: str, run_id: str) -> None:
        raise AssertionError((initiative_id, run_id))
