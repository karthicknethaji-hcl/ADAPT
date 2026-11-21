"""Tests for the reference loader (spec 10 REF-01 to REF-09; stories R1 to R4; M2 change request).

Synthetic file only: the structure and the recorded words are the real ones, every name, quote and
id is made up. The real file is read only by the golden tests.
"""

import base64
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from loaders.errors import (
    ReferenceFileChanged,
    ReferenceFileUnreadable,
    ReferenceLoadError,
    ReferenceValueNotMapped,
)
from loaders.reference_loader import STEPS, ReferenceLoader
from loaders.reference_manifest import INDUSTRY, INITIATIVE_ID, Manifest
from loaders.reference_mapping import SourceResolver
from repository.errors import DuplicateUnit, LoaderBusy, WriteFailed
from repository.interface import LoadedInitiative
from repository.json_store import JsonFileRepository
from repository.models import Unit
from repository.staging import StagingArea
from tests.backend.helpers import loose, ticking_clock
from tests.backend.reference_fixture import (
    DATA_URI,
    JPEG,
    on_disk_names,
    synthetic_blocks,
    write_demo_folder,
)


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    return tmp_path / "data"


@pytest.fixture
def demo(tmp_path: Path) -> tuple[Path, Manifest]:
    return write_demo_folder(tmp_path / "demo")


def _loader(
    data_dir: Path, demo_dir: Path, manifest: Manifest, progress: Any = None
) -> ReferenceLoader:
    return ReferenceLoader(
        data_dir, demo_dir, manifest=manifest, clock=ticking_clock(), progress=progress
    )


def _units(data_dir: Path, kind: str) -> dict[str, Unit]:
    repository = JsonFileRepository(data_dir)
    return {unit.id: unit for unit in repository.list_units(INITIATIVE_ID, kind)}


def _listed(data_dir: Path) -> list[str]:
    repository = JsonFileRepository(data_dir)
    return [
        load.record.id
        for load in repository.list_initiatives()
        if isinstance(load, LoadedInitiative)
    ]


def _staging_entries(data_dir: Path) -> list[str]:
    staging = data_dir / "staging"
    if not staging.exists():
        return []
    return sorted(entry.name for entry in staging.iterdir() if entry.name != ".loader.lock")


# --- R1: first load -----------------------------------------------------------------------------


def test_R1_the_reference_initiative_appears_flagged_as_the_reference_run(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    outcome = _loader(data_dir, folder, manifest).ensure()
    assert outcome.created is True and outcome.state == "loaded" and outcome.problems == ()
    record = JsonFileRepository(data_dir).get_initiative(INITIATIVE_ID)
    assert record.reference is True and record.synthetic is False
    assert record.name == "SWIFT PTW" and record.industry == INDUSTRY == "Manufacturing"
    assert record.owner == "local"


def test_R1_the_load_reports_its_seven_named_steps_in_order(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    seen: list[tuple[str, int, int]] = []
    _loader(data_dir, folder, manifest, progress=lambda *step: seen.append(step)).ensure()
    assert [name for name, _, _ in seen] == list(STEPS)
    assert [index for _, index, _ in seen] == list(range(7))
    assert {total for _, _, total in seen} == {7}


def test_R1_a_hash_mismatch_stops_the_load_names_the_difference_and_creates_nothing(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    path = folder / manifest.file_name
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ReferenceFileChanged) as caught:
        _loader(data_dir, folder, manifest).ensure()
    assert manifest.file_sha256 in caught.value.message
    assert _listed(data_dir) == []
    assert not (data_dir / "initiatives").exists()
    assert _staging_entries(data_dir) == []  # the staging folder was removed too


def test_R1_a_missing_file_creates_nothing_and_names_where_to_place_it(
    data_dir: Path, tmp_path: Path
) -> None:
    manifest = Manifest(file_name="not_here.html")
    with pytest.raises(ReferenceLoadError) as caught:
        _loader(data_dir, tmp_path / "empty", manifest).ensure()
    assert caught.value.kind == "file_missing" and "not_here.html" in caught.value.message
    assert _listed(data_dir) == []


# --- REF-04: what is stored ---------------------------------------------------------------------


def test_REF04_a_unit_keeps_the_whole_original_entry_verbatim_and_says_it_is_an_import(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    raw = {entry["id"]: entry for entry in synthetic_blocks()["cm"]["units"]}
    stored = _units(data_dir, "evidence_unit")
    assert set(stored) == set(raw)
    for unit_id, unit in stored.items():
        assert unit.model_extra is not None
        assert unit.model_extra["recorded"] == raw[unit_id]
        assert unit.origin == "reference_import" and unit.created_by == "reference_import:v0.8"
        assert (unit.basis, unit.confidence, unit.provenance) == ("Not recorded",) * 3


def test_REF04_recorded_basis_confidence_and_provenance_are_kept_where_the_file_holds_them(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    step = _units(data_dir, "process_step")["CW-01"]
    assert (step.basis, step.confidence, step.provenance) == ("Stated", "High", "Automated")
    assert step.verification == "proposed" and step.review == "not_reviewed"
    assert step.source_id == "1A" and step.location == "s1"
    assert step.model_extra is not None and step.model_extra["unit_ids"] is None


def test_REF04_the_recorded_verification_wording_becomes_the_product_value(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    units = _units(data_dir, "evidence_unit")
    assert units["EU-1A-001-01"].verification == "verified"
    assert units["EU-1B-HW-001-01"].verification == "vision_spot_check_pending"


def test_REF04_a_cells_confidence_word_med_becomes_medium_and_the_letter_is_part_of_its_id(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    cells = _units(data_dir, "raci_cell")
    # R-01 holds both R and A in row RC-CW-01: two cells, so the id needs the letter.
    assert {"RC-CW-01.R-01.R", "RC-CW-01.R-01.A"} <= set(cells)
    assert cells["RC-CW-01.R-01.A"].confidence == "Medium"
    assert (
        cells["RC-CW-01.R-02.C"].basis == "Inferred"
        and cells["RC-CW-01.R-02.C"].confidence == "Low"
    )
    assert cells["RC-CW-01.R-01.R"].source_id == "1A" and cells["RC-CW-01.R-01.R"].location == "s1"


def test_REF04_a_legal_rule_carries_verify_externally_and_must_have_stays_proposed(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    rules = _units(data_dir, "rule")
    assert "verify_externally" in rules["LG-01"].flags
    assert "verify_externally" not in rules["SD-01"].flags
    must_have = rules["SD-01"].model_extra["must_have"]  # type: ignore[index]
    assert must_have["value"] == "Yes" and must_have["status"] == "proposed"
    assert must_have["criteria"] is None


def test_REF04_an_open_item_takes_its_source_from_the_first_unit_it_cites_and_links_them_all(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    items = _units(data_dir, "open_item")
    difference = items["DF-01"]
    assert difference.source_id == "1A" and difference.location == "Page 1"
    assert difference.excerpt == "Synthetic quote of EU-1A-001-01"
    assert difference.links == [
        {"kind": "evidence_unit", "id": "EU-1A-001-01"},
        {"kind": "evidence_unit", "id": "EU-1B-CW-001-01"},
    ]
    assert (
        difference.model_extra is not None and difference.model_extra["open_type"] == "Difference"
    )
    assert items["RNS-01"].model_extra["open_type"] == "Not Supplied"  # type: ignore[index]


def test_REF04_the_q_log_word_blocking_is_kept_as_blocking_and_no_priority_is_chosen(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    clarifications = _units(data_dir, "clarification")
    blocked = clarifications["Q-01"].model_extra
    assert (
        blocked is not None
        and blocked["priority"] == "Not recorded"
        and blocked["blocking"] is True
    )
    assert clarifications["Q-02"].model_extra["priority"] == "High"  # type: ignore[index]
    assert clarifications["OQ-01"].links == [{"kind": "open_item", "id": "DF-01"}]
    assert clarifications["RQ-01"].links == [{"kind": "role", "id": "R-01"}]


def test_REF04_authority_statements_get_an_id_from_the_role_and_their_order(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    assert set(_units(data_dir, "authority")) == {"R-01.AUTH-1", "R-01.AUTH-2"}


def test_REF04_structural_records_are_stored_as_recorded(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    repository = JsonFileRepository(data_dir)
    raw = synthetic_blocks()
    assert repository.read_records(INITIATIVE_ID, "capability_nodes") == raw["cm"]["nodes"]
    assert repository.read_records(INITIATIVE_ID, "raci_rows") == raw["rm"]["rows"]
    assert repository.read_records(INITIATIVE_ID, "page_coverage") == raw["reg"]["coverage_1a"]
    lanes = repository.read_records(INITIATIVE_ID, "lanes")
    assert isinstance(lanes, dict) and [len(lanes[v]) for v in ("CW", "HW", "CS")] == [1, 2, 1]  # type: ignore[arg-type]


# --- Gap 3: sources -----------------------------------------------------------------------------


def test_gap3_the_files_own_source_ids_resolve_to_source_records(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    units = _units(data_dir, "evidence_unit")
    assert units["EU-1B-CW-001-01"].source_id == "CW"
    assert units["EU-1B-HW-001-01"].source_id == "HW"
    assert units["EU-1C-001-01"].source_id == "1C"  # target content stays out of as-is, see R3


def test_gap3_a_stated_source_that_does_not_resolve_rejects_the_load_and_creates_nothing(
    data_dir: Path, tmp_path: Path
) -> None:
    blocks = synthetic_blocks()
    blocks["cm"]["units"][0]["src"] = "ZZ-UNKNOWN"
    folder, manifest = write_demo_folder(tmp_path / "demo", blocks)
    with pytest.raises(ReferenceValueNotMapped) as caught:
        _loader(data_dir, folder, manifest).ensure()
    assert "does not resolve" in caught.value.message
    assert "ZZ-UNKNOWN" not in caught.value.message  # the value is not echoed
    assert _listed(data_dir) == [] and _staging_entries(data_dir) == []


def test_REF06_a_unit_whose_source_is_not_in_the_stored_sources_is_counted_and_marks_it_incomplete(
    data_dir: Path, demo: tuple[Path, Manifest], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The check reads the STORED data: force every unit to name a source nobody stored."""
    folder, manifest = demo
    monkeypatch.setattr(SourceResolver, "resolve", lambda self, doc, where: "ZZ-NOT-STORED")
    outcome = _loader(data_dir, folder, manifest).ensure()
    assert outcome.state == "incomplete"
    unresolved = [check for check in outcome.checks if check.name == "stated_sources_unresolved"]
    assert len(unresolved) == 1 and unresolved[0].expected == 0 and not unresolved[0].ok
    assert (unresolved[0].actual or 0) > 0
    assert any(problem.startswith("stated_sources_unresolved:") for problem in outcome.problems)


def test_gap24_two_cells_with_the_same_row_role_and_letter_reject_the_load_and_create_nothing(
    data_dir: Path, tmp_path: Path
) -> None:
    blocks = synthetic_blocks()
    first_row = blocks["rm"]["rows"][0]
    first_row["cells"].append(dict(first_row["cells"][0]))
    folder, manifest = write_demo_folder(tmp_path / "demo", blocks)
    with pytest.raises(DuplicateUnit):
        _loader(data_dir, folder, manifest).ensure()
    assert _listed(data_dir) == [] and _staging_entries(data_dir) == []


@pytest.mark.parametrize(
    ("where", "change"),
    [
        ("units", ("vf", "Some other wording")),
        ("cw_steps", ("mode", "Manual - reviewed")),
        ("cw_steps", ("conf", "Certain")),
        ("rules", ("must", "N")),
        ("questions", ("priority", "Urgent")),
    ],
)
def test_REF04_a_recorded_word_with_no_meaning_in_the_product_rejects_the_load(
    data_dir: Path, tmp_path: Path, where: str, change: tuple[str, str]
) -> None:
    blocks = synthetic_blocks()
    block = {"units": "cm", "cw_steps": "reg", "rules": "rm", "questions": "reg"}[where]
    blocks[block][where][0][change[0]] = change[1]
    folder, manifest = write_demo_folder(tmp_path / "demo", blocks)
    with pytest.raises(ReferenceValueNotMapped) as caught:
        _loader(data_dir, folder, manifest).ensure()
    assert change[1] not in caught.value.message
    assert _listed(data_dir) == []


def test_REF04_a_record_of_the_wrong_shape_rejects_the_load_naming_the_field(
    data_dir: Path, tmp_path: Path
) -> None:
    blocks = synthetic_blocks()
    blocks["cm"]["units"][0]["l4"] = "not a list"
    folder, manifest = write_demo_folder(tmp_path / "demo", blocks)
    with pytest.raises(ReferenceFileUnreadable) as caught:
        _loader(data_dir, folder, manifest).ensure()
    assert "cm.units[1]" in caught.value.message and "l4" in caught.value.message
    assert "not a list" not in caught.value.message


def test_REF04_records_that_state_no_source_are_flagged_and_counted_not_given_one(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    roles = _units(data_dir, "role")
    assert (
        roles["R-01"].source_id == "1A" and roles["R-01"].location == "s2"
    )  # its own qualification
    assert roles["R-02"].source_id == "" and "no-source-recorded" in roles["R-02"].flags
    assert "no-source-recorded" not in roles["R-01"].flags
    load = JsonFileRepository(data_dir).get_initiative(INITIATIVE_ID).load
    assert load is not None
    assert loose(load)["notes"]["units_without_recorded_source"] == {
        "clarification": 4,
        "responsibility": 2,
        "role": 1,
    }


# --- Ruling B: multi-L4 -------------------------------------------------------------------------


def test_R2_a_unit_with_more_than_one_l4_is_flagged_kept_as_recorded_and_counted_on_the_load_record(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    outcome = _loader(data_dir, folder, manifest).ensure()
    assert outcome.state == "loaded"  # the loader does not reject it
    units = _units(data_dir, "evidence_unit")
    multi = units["EU-1B-HW-001-01"]
    assert "multi-L4" in multi.flags
    assert multi.model_extra is not None
    assert multi.model_extra["placement"]["l4_ids"] == ["C1.1.1.1", "C1.1.1.2"]  # no tag chosen
    assert multi.model_extra["recorded"]["l4"] == ["C1.1.1.1", "C1.1.1.2"]  # data unedited
    assert "multi-L4" not in units["EU-1A-001-01"].flags
    load = JsonFileRepository(data_dir).get_initiative(INITIATIVE_ID).load
    assert load is not None and loose(load)["notes"]["multi_l4_units"] == 1


# --- R2 and REF-06: the count check -------------------------------------------------------------


def test_R2_every_count_in_the_manifest_equals_the_stored_data(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    outcome = _loader(data_dir, folder, manifest).ensure()
    assert len(outcome.checks) == len(manifest.expected) and all(c.ok for c in outcome.checks)
    load = JsonFileRepository(data_dir).get_initiative(INITIATIVE_ID).load
    assert load is not None and load["state"] == "loaded" and load["problems"] == []
    assert loose(load)["file"]["sha256"] == manifest.file_sha256


def test_R2_a_count_that_does_not_match_marks_the_initiative_incomplete_and_lists_the_difference(
    data_dir: Path, tmp_path: Path
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    wrong = Manifest(
        file_name=manifest.file_name,
        file_sha256=manifest.file_sha256,
        file_size_bytes=manifest.file_size_bytes,
        expected={**manifest.expected, "evidence_units": manifest.expected["evidence_units"] + 1},
    )
    outcome = _loader(data_dir, folder, wrong).ensure()
    assert outcome.created is True and outcome.state == "incomplete"
    assert outcome.problems == ("evidence_units: expected 5, found 4",)
    record = JsonFileRepository(data_dir).get_initiative(INITIATIVE_ID)
    assert record.load is not None and record.load["state"] == "incomplete"
    failing = [c for c in loose(record.load)["checks"] if not c["ok"]]
    assert [c["name"] for c in failing] == ["evidence_units"]
    assert _listed(data_dir) == [INITIATIVE_ID]  # present, and honest about what is wrong


def test_R3_target_content_is_not_counted_as_as_is_evidence(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    outcome = _loader(data_dir, folder, manifest).ensure()
    checks = {c.name: c.actual for c in outcome.checks}
    assert checks["evidence_units"] == 4
    assert checks["evidence_units_from_1c"] == 1 and checks["evidence_units_as_is"] == 3


# --- REF-08: files and images -------------------------------------------------------------------


def test_REF08_page_images_and_source_files_are_stored_and_the_files_are_hashed(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    repository = JsonFileRepository(data_dir)
    assert repository.list_uploads(INITIATIVE_ID, subfolder="pages") == [
        "1A_s001.jpg",
        "1A_s002.jpg",
        "1A_s003.jpg",
    ]
    base = data_dir / "initiatives" / INITIATIVE_ID / "uploads"
    assert (base / "pages" / "1A_s003.jpg").read_bytes() == JPEG
    assert len(repository.list_uploads(INITIATIVE_ID)) == len(on_disk_names())
    sources = repository.read_records(INITIATIVE_ID, "sources")
    assert isinstance(sources, dict)
    by_id = {entry["id"]: entry for entry in loose(sources)["sources"]}
    first = by_id["1A"]["own_files"][0]
    assert first["upload_name"] == "1A_S1_Guide.pdf"
    assert first["sha256"] == hashlib.sha256(b"synthetic source file S1_Guide.pdf").hexdigest()
    assert by_id["CS"]["own_files"] == [] and by_id["CS"]["slice_of_another_source"] is True
    assert [f["upload_name"] for f in by_id["SWIFT"]["own_files"]] == [
        "SWIFT_S5_Print_A.pdf",
        "SWIFT_S5_Print_B.pdf",
    ]


def test_REF08_a_source_file_that_is_not_there_makes_the_initiative_incomplete_and_names_it(
    data_dir: Path, tmp_path: Path
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo", with_source_files=False)
    outcome = _loader(data_dir, folder, manifest).ensure()
    assert outcome.state == "incomplete"
    assert any("S1_Guide.pdf" in problem and "not found" in problem for problem in outcome.problems)
    assert any(
        problem.startswith("source_files: expected 8, found 0") for problem in outcome.problems
    )
    assert _listed(data_dir) == [INITIATIVE_ID]


@pytest.mark.parametrize(
    "bad",
    [
        "data:image/png;base64," + base64.b64encode(JPEG).decode(),
        "data:image/jpeg;base64," + base64.b64encode(b"not a jpeg at all").decode(),
        "data:image/jpeg;base64,!!!not base64!!!",
    ],
)
def test_REF08_an_image_that_is_not_a_jpeg_data_uri_rejects_the_load(
    data_dir: Path, tmp_path: Path, bad: str
) -> None:
    blocks = synthetic_blocks()
    blocks["slides"]["1"] = bad
    folder, manifest = write_demo_folder(tmp_path / "demo", blocks)
    with pytest.raises(ReferenceFileUnreadable):
        _loader(data_dir, folder, manifest).ensure()
    assert _listed(data_dir) == []


def test_REF08_a_slide_in_both_image_blocks_rejects_the_load(
    data_dir: Path, tmp_path: Path
) -> None:
    blocks = synthetic_blocks()
    blocks["rmslides"]["1"] = DATA_URI
    folder, manifest = write_demo_folder(tmp_path / "demo", blocks)
    with pytest.raises(ReferenceFileUnreadable, match="both image blocks"):
        _loader(data_dir, folder, manifest).ensure()


# --- REF-01, REF-09, gap 9: when it loads, restart, crash, double start ------------------------


def test_REF01_a_second_start_with_the_initiative_present_does_nothing(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    first = _loader(data_dir, folder, manifest).ensure()
    path = data_dir / "initiatives" / INITIATIVE_ID / "initiative.json"
    before = path.read_bytes()
    second = _loader(data_dir, folder, manifest).ensure()
    assert (first.created, second.created) == (True, False) and second.state == "loaded"
    assert path.read_bytes() == before


def test_R4_deleting_the_initiatives_data_and_restarting_loads_the_reference_data_again(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    # Live edits made on top are lost with the folder: that is the way back to the loaded data.
    JsonFileRepository(data_dir).delete_initiative(INITIATIVE_ID)
    assert _listed(data_dir) == []
    again = _loader(data_dir, folder, manifest).ensure()
    assert again.created is True and _listed(data_dir) == [INITIATIVE_ID]


def test_gap9_a_failure_at_the_last_step_leaves_nothing_that_home_could_list_and_a_retry_works(
    data_dir: Path, demo: tuple[Path, Manifest], monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, manifest = demo

    def fail(self: StagingArea, area: Path, initiative_id: str) -> None:
        raise WriteFailed("x", "disk trouble", retryable=True, kept="No initiative was created.")

    monkeypatch.setattr(StagingArea, "install", fail)
    with pytest.raises(WriteFailed):
        _loader(data_dir, folder, manifest).ensure()
    assert _listed(data_dir) == [] and _staging_entries(data_dir) == []
    monkeypatch.undo()
    assert _loader(data_dir, folder, manifest).ensure().state == "loaded"


def test_gap9_a_staging_folder_left_by_a_crash_is_removed_at_the_next_start(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    dead = data_dir / "staging" / "load-dead0000"
    (dead / "initiatives").mkdir(parents=True)
    (dead / "initiatives" / "left.txt").write_text("left over", encoding="utf-8")
    _loader(data_dir, folder, manifest).ensure()
    assert not dead.exists() and _staging_entries(data_dir) == []


def test_gap9_a_second_loader_while_one_is_running_is_refused_and_does_nothing(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    with StagingArea(data_dir).exclusive(), pytest.raises(LoaderBusy):
        _loader(data_dir, folder, manifest).ensure()
    assert _listed(data_dir) == []


def test_gap9_an_unreadable_stored_initiative_is_not_replaced(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    broken = data_dir / "initiatives" / INITIATIVE_ID
    broken.mkdir(parents=True)
    (broken / "initiative.json").write_text("{ not json", encoding="utf-8")
    with pytest.raises(ReferenceLoadError, match="not replaced"):
        _loader(data_dir, folder, manifest).ensure()
    assert (broken / "initiative.json").read_text(encoding="utf-8") == "{ not json"


def test_gap9_a_folder_with_the_id_but_no_initiative_file_is_not_overwritten(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    stray = data_dir / "initiatives" / INITIATIVE_ID
    stray.mkdir(parents=True)
    (stray / "note.txt").write_text("someone's file", encoding="utf-8")
    with pytest.raises(WriteFailed, match="already exists"):
        _loader(data_dir, folder, manifest).ensure()
    assert (stray / "note.txt").read_text(encoding="utf-8") == "someone's file"


# --- Deterministic builds -----------------------------------------------------------------------


def test_the_same_file_gives_byte_identical_stored_files_in_two_data_folders(
    tmp_path: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    first, second = tmp_path / "data_a", tmp_path / "data_b"
    _loader(first, folder, manifest).ensure()
    _loader(second, folder, manifest).ensure()
    names = sorted(
        path.relative_to(first / "initiatives" / INITIATIVE_ID).as_posix()
        for path in (first / "initiatives" / INITIATIVE_ID).rglob("*")
        if path.is_file()
    )
    assert any(name.startswith("units/") for name in names) and any(
        name.startswith("records/") for name in names
    )
    for name in names:
        left = (first / "initiatives" / INITIATIVE_ID / name).read_bytes()
        right = (second / "initiatives" / INITIATIVE_ID / name).read_bytes()
        assert left == right, name


def test_every_stored_unit_file_is_valid_json_a_unit_list(
    data_dir: Path, demo: tuple[Path, Manifest]
) -> None:
    folder, manifest = demo
    _loader(data_dir, folder, manifest).ensure()
    units_dir = data_dir / "initiatives" / INITIATIVE_ID / "units"
    kinds = sorted(path.stem for path in units_dir.glob("*.json"))
    assert kinds == sorted(
        [
            "authority",
            "clarification",
            "duty",
            "evidence_unit",
            "open_item",
            "process_step",
            "raci_cell",
            "responsibility",
            "role",
            "role_conflict",
            "rule",
            "signature_line",
        ]
    )
    for kind in kinds:
        data = json.loads((units_dir / f"{kind}.json").read_text(encoding="utf-8"))
        assert isinstance(data, list) and data
