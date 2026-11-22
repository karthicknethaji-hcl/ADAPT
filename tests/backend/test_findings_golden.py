"""Golden tests (spec 09 4.1, M6 row; spec 05 story D4, D6; spec 10 section 4): the findings tabs on
the real v0.8 file, compared with the recorded registers BY COUNTS AND IDS ONLY.

These read engagements/basf-ptw/, which is BASF-confidential and gitignored, so they run only
where it
is. When absent they SKIP and say so; set GOLDEN_REQUIRED=1 and an absent file FAILS instead (the
sign-off run uses it). Assertion messages hold counts and ids, never file text. Nothing here is a
validation of any model output: M6a runs no model.
"""

import os
from pathlib import Path

import pytest

from discover.edit_errors import EditConflict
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
    pytest.skip(f"golden: {where} is absent, so the findings counts were not checked")


@pytest.fixture(scope="module")
def service(tmp_path_factory: pytest.TempPathFactory) -> FindingsService:
    _require_the_real_file()
    data_dir = tmp_path_factory.mktemp("golden-findings") / "data"
    ReferenceLoader(data_dir, DEMO_DIR, clock=ticking_clock()).ensure()
    return FindingsService(
        JsonFileRepository(data_dir, clock=ticking_clock()),
        ensure_editable=lambda _initiative: None,
        open_items_computed=lambda _initiative: [],
        clock=ticking_clock(),
    )


def test_D4_the_computed_row_flags_equal_the_recorded_ones(service: FindingsService) -> None:
    """49 rows with no A, 3 with joint A, 7 with no role (spec 10: 56 rows have no A)."""
    state = service.roles(INITIATIVE_ID)
    coverage = state.coverage
    assert coverage is not None
    assert (coverage.total, coverage.no_a, coverage.joint, coverage.no_role) == (111, 49, 3, 7)
    assert coverage.one == 111 - 49 - 3 - 7


def test_D4_the_roles_and_rules_registers_have_the_recorded_counts(
    service: FindingsService,
) -> None:
    state = service.roles(INITIATIVE_ID)
    assert len(state.roles) == 24
    assert sorted(role.tier or "" for role in state.roles).count("Core") == 13
    assert len(state.rules) == 23
    assert len(state.conflicts) == 15
    assert {row.variant for row in state.rows} == {"CW", "HW", "CS"}


def test_D4_the_recorded_letters_are_234_with_200_stated_and_34_inferred(
    service: FindingsService,
) -> None:
    letters = [
        item for row in service.roles(INITIATIVE_ID).rows for c in row.cells for item in c.letters
    ]
    assert len(letters) == 234
    assert sum(1 for item in letters if item.kind == "stated") == 200
    assert sum(1 for item in letters if item.kind == "inferred") == 34
    by_letter = {key: sum(1 for item in letters if item.letter == key) for key in "RACI"}
    assert by_letter == {"R": 142, "A": 58, "C": 3, "I": 31}


def test_D6_as_is_units_are_311_and_the_1c_units_are_not_counted(service: FindingsService) -> None:
    state = service.coverage(INITIATIVE_ID)
    assert len(state.groups) == 7
    assert sum(group.total for group in state.groups) == 24
    counted = sum(row.units or 0 for group in state.groups for row in group.rows)
    assert state.computed is True
    assert counted == 311


def test_D6_the_gaps_tab_lists_the_recorded_differences_and_documents_not_supplied(
    service: FindingsService,
) -> None:
    gaps = service.gaps(INITIATIVE_ID)
    by_type = {kind: sum(1 for item in gaps.items if item.type == kind) for kind in gaps.types}
    assert by_type["Difference"] == 27 and by_type["Not Supplied"] == 22
    assert by_type["Role Conflict"] == 15
    assert len(gaps.questions) == 55  # Q 24, OQ 21, RQ 10 as the file records them


def test_D5_every_one_of_the_23_rules_can_be_sent_once(service: FindingsService) -> None:
    rules = service.roles(INITIATIVE_ID).rules
    sent = [service.send_to_requirements(INITIATIVE_ID, rule.id) for rule in rules]
    assert len({stub.id for stub in sent}) == 23
    with pytest.raises(EditConflict):
        service.send_to_requirements(INITIATIVE_ID, rules[0].id)
