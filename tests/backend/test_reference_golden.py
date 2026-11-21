"""Golden tests: the real v0.8 file (spec 10 stories R1 to R3; spec 09 section 4.1, M2 acceptance).

These read engagements/basf-ptw/WS1_AsIsProcessMap_RoleMatrix.html, which is BASF-confidential and
gitignored, so they run only where the file is. When it is absent they SKIP and say so, and
`scripts/check.ps1` prints how many were skipped. Set GOLDEN_REQUIRED=1 and an absent file FAILS
instead; the sign-off run uses it. Assertion messages hold counts and ids, never file text.
"""

import os
from collections import Counter
from pathlib import Path

import pytest

from app.services.initiatives import InitiativeService
from loaders.reference_blocks import read_blocks
from loaders.reference_loader import LoadOutcome, ReferenceLoader
from loaders.reference_manifest import FILE_NAME, INITIATIVE_ID, Manifest
from repository.json_store import JsonFileRepository
from repository.models import Unit
from tests.backend.helpers import loose, ticking_clock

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
    pytest.skip(f"golden: {where} is absent, so the real reference counts were not checked")


@pytest.fixture(scope="module")
def loaded(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, LoadOutcome]:
    _require_the_real_file()
    data_dir = tmp_path_factory.mktemp("golden") / "data"
    outcome = ReferenceLoader(data_dir, DEMO_DIR, clock=ticking_clock()).ensure()
    return data_dir, outcome


def _units(data_dir: Path, kind: str) -> list[Unit]:
    return JsonFileRepository(data_dir).list_units(INITIATIVE_ID, kind)


def test_R1_the_real_file_loads_completely_and_every_manifest_count_equals_the_stored_data(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    _, outcome = loaded
    failed = [
        f"{c.name}: expected {c.expected}, found {c.actual}" for c in outcome.checks if not c.ok
    ]
    assert failed == [] and outcome.problems == ()
    assert outcome.created is True and outcome.state == "loaded"
    assert len(outcome.checks) >= 60  # the whole table of spec 10 section 4 is checked


def test_R1_the_capability_map_has_118_nodes_in_four_levels_and_the_l0_wrapper(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    nodes = JsonFileRepository(data_dir).read_records(INITIATIVE_ID, "capability_nodes")
    assert isinstance(nodes, list)
    levels: Counter[int] = Counter(loose(node)["lv"] for node in nodes if isinstance(node, dict))
    assert dict(levels) == {0: 1, 1: 1, 2: 7, 3: 24, 4: 86}
    assert sum(count for level, count in levels.items() if level >= 1) == 118


def test_R1_the_steps_show_90_and_the_raci_matrix_111_rows(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    steps = _units(data_dir, "process_step")
    assert len(steps) == 90
    assert Counter(step.model_extra["variant"] for step in steps if step.model_extra) == {
        "CW": 29,
        "HW": 31,
        "CS": 30,
    }
    rows = JsonFileRepository(data_dir).read_records(INITIATIVE_ID, "raci_rows")
    assert isinstance(rows, list) and len(rows) == 111
    kinds = Counter(row["kind"] for row in rows if isinstance(row, dict))
    assert dict(kinds) == {"step": 93, "cp": 18}


def test_R2_evidence_units_total_336_of_which_288_are_text_and_48_vision(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    units = _units(data_dir, "evidence_unit")
    assert len(units) == 336
    modes = Counter(unit.model_extra["mode"] for unit in units if unit.model_extra)
    assert dict(modes) == {"text": 288, "vision": 48}
    assert Counter(unit.verification for unit in units) == {
        "verified": 288,
        "vision_spot_check_pending": 48,
    }


def test_R2_differences_total_27_roles_24_and_the_other_spec_10_counts_hold(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    items = _units(data_dir, "open_item")
    types = Counter(item.model_extra["open_type"] for item in items if item.model_extra)
    assert dict(types) == {"Difference": 27, "Not Supplied": 22} and len(items) == 49
    assert len(_units(data_dir, "role")) == 24
    assert len(_units(data_dir, "rule")) == 23
    assert len(_units(data_dir, "role_conflict")) == 15
    cells = _units(data_dir, "raci_cell")
    assert len(cells) == 234
    assert Counter(cell.basis for cell in cells) == {"Stated": 200, "Inferred": 34}
    assert Counter(cell.model_extra["letter"] for cell in cells if cell.model_extra) == {
        "R": 142,
        "A": 58,
        "C": 3,
        "I": 31,
    }


def test_R3_the_as_is_evidence_total_is_311_and_the_25_units_from_1c_are_not_in_it(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    sources = Counter(unit.source_id for unit in _units(data_dir, "evidence_unit"))
    assert sources["1C"] == 25
    assert sum(count for source, count in sources.items() if source != "1C") == 311
    assert dict(sources) == {"1A": 239, "CW": 43, "HW": 29, "1C": 25}


def test_ruling_B_the_21_units_with_more_than_one_l4_are_flagged_and_counted_not_decided(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    units = _units(data_dir, "evidence_unit")
    flagged = [unit for unit in units if "multi-L4" in unit.flags]
    assert len(flagged) == 21
    for unit in flagged:
        assert unit.model_extra is not None
        # the recorded tags are all still there: no L4 was chosen and the data was not edited
        assert unit.model_extra["placement"]["l4_ids"] == unit.model_extra["recorded"]["l4"]
        assert len(unit.model_extra["recorded"]["l4"]) >= 2
    load = JsonFileRepository(data_dir).get_initiative(INITIATIVE_ID).load
    assert load is not None and loose(load)["notes"]["multi_l4_units"] == 21


def test_REF04_nothing_is_invented_unrecorded_values_are_not_recorded_and_recorded_ones_are_kept(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    for unit in _units(data_dir, "evidence_unit"):
        assert (unit.basis, unit.confidence, unit.provenance) == ("Not recorded",) * 3
    steps = _units(data_dir, "process_step")
    assert {(s.basis, s.confidence, s.provenance) for s in steps} == {
        ("Stated", "High", "Automated")
    }
    cells = _units(data_dir, "raci_cell")
    assert {cell.provenance for cell in cells} == {"Not recorded"}
    assert {cell.confidence for cell in cells} == {"High", "Medium", "Low"}  # "Med" is Medium
    for kind in ("evidence_unit", "process_step", "raci_cell", "rule", "open_item"):
        assert {unit.origin for unit in _units(data_dir, kind)} == {"reference_import"}


def test_REF04_every_stored_unit_keeps_its_whole_original_entry_unchanged(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    blocks = read_blocks(REAL_FILE, Manifest())
    raw_units = {entry["id"]: entry for entry in blocks.cm["units"] if isinstance(entry, dict)}  # type: ignore[union-attr]
    stored = {unit.id: unit for unit in _units(data_dir, "evidence_unit")}
    assert set(stored) == set(raw_units)
    mismatched = [
        unit_id
        for unit_id, unit in stored.items()
        if (unit.model_extra or {}).get("recorded") != raw_units[unit_id]
    ]
    assert mismatched == []
    raw_steps = [
        entry
        for key in ("cw_steps", "hw_steps", "cs_steps")
        for entry in blocks.reg[key]  # type: ignore[union-attr]
        if isinstance(entry, dict)
    ]
    steps = {unit.id: unit for unit in _units(data_dir, "process_step")}
    recorded_steps = [(steps[loose(e)["id"]].model_extra or {}).get("recorded") for e in raw_steps]
    assert recorded_steps == raw_steps


def test_REF04_the_records_that_state_no_source_are_counted_on_the_load_record(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    load = JsonFileRepository(data_dir).get_initiative(INITIATIVE_ID).load
    assert load is not None
    # 14 roles name no qualification source; the responsibility items name a slide and no document;
    # the 55 questions name their sources only as free text. Every other unit names a source.
    assert loose(load)["notes"]["units_without_recorded_source"] == {
        "clarification": 55,
        "responsibility": 63,
        "role": 14,
    }


def test_H6_the_home_service_on_the_real_file_gives_the_values_the_card_was_planned_with(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    entry = InitiativeService(JsonFileRepository(data_dir)).entry(INITIATIVE_ID)
    assert entry.phases == ["supplied", "current", "todo", "todo", "todo"]
    assert entry.open_items == 49  # 27 differences and 22 items not supplied, none "closed"
    assert entry.next == "Confirm the baseline" and entry.attention == "Confirm the baseline"
    assert entry.industry == "Manufacturing" and entry.badge == "reference" and entry.protected
    # the capabilities are the map's nodes at levels 1 to 4, as the load record counted them
    assert entry.capabilities == Manifest().expected["capability_nodes_l1_to_l4"]
    assert entry.deliverables is None and entry.load is not None and entry.load.state == "loaded"


def test_REF08_75_page_images_and_8_source_files_are_stored(
    loaded: tuple[Path, LoadOutcome],
) -> None:
    data_dir, _ = loaded
    repository = JsonFileRepository(data_dir)
    assert len(repository.list_uploads(INITIATIVE_ID, subfolder="pages")) == 75
    assert len(repository.list_uploads(INITIATIVE_ID)) == 8


def test_REF01_a_second_start_does_nothing(loaded: tuple[Path, LoadOutcome]) -> None:
    data_dir, _ = loaded
    again = ReferenceLoader(data_dir, DEMO_DIR, clock=ticking_clock()).ensure()
    assert again.created is False and again.state == "loaded"
