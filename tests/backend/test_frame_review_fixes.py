"""Tests for what the M4a code review and the spec-conformance check found (stories F2 to F5, S-F6;
requirement IDs FRM-07, FRM-11, FRM-17, FRM-19, FRM-20; DR-3). Each test names the finding it
closes. Nothing here calls the live API. Test data is synthetic."""

import io
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook  # type: ignore[import-untyped]

from frame import workbook as workbook_module
from frame.errors import ImportRefused, StructureRefused
from frame.models import CapabilityMap, CapabilityNode, NodeSource
from frame.pipeline import ReviewBounds, size_warnings
from frame.service import FrameService
from frame.workbook import read_model
from repository.errors import WriteFailed
from tests.backend.frame_support import FrameRig, reply, synthetic_nodes
from tests.backend.helpers import make_unit
from tests.backend.runs_support import FakeGateway, result
from tests.backend.test_frame_workbook import (
    CAPABILITY,
    GROUP,
    ROOT,
    TOTALS_HEADER,
    import_bytes,
)

THREE_LEVELS = import_bytes(
    [ROOT, GROUP, CAPABILITY], [TOTALS_HEADER, [1, 1], [2, 1], [3, 1], [4, 0]]
)


# --- the import is checked as a map (review M1) -----------------------------------------------


def test_F3_a_model_with_three_levels_is_refused_with_the_reason_and_nothing_is_kept(
    tmp_path: Path,
) -> None:
    # The file's own counts match, so the reader alone accepts it; the map check does not.
    assert read_model(THREE_LEVELS).ok
    rig = FrameRig(tmp_path)
    read, check = rig.frame.check_import(THREE_LEVELS)
    assert not read.ok and read.nodes == () and not check.ok
    assert "four-level map" in check.problems[0] and "level 4" in check.problems[0]
    initiative_id = rig.new_initiative("Imported")
    with pytest.raises(ImportRefused, match="four-level map"):
        rig.frame.import_model(initiative_id, "Imported", "Insurance", "m.xlsx", THREE_LEVELS)
    assert rig.frame.state(initiative_id).map is None


def test_F3_importing_with_an_earlier_reading_does_not_parse_the_file_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = FrameRig(tmp_path)
    data = import_bytes()
    reading = FrameService.read_import(data)
    assert reading.ok
    calls: list[int] = []

    def counting(raw: bytes) -> Any:
        calls.append(len(raw))
        return read_model(raw)

    monkeypatch.setattr("frame.service.read_model", counting)
    initiative_id = rig.new_initiative("Imported")
    rig.frame.import_model(initiative_id, "Imported", "Insurance", "m.xlsx", data, read=reading)
    assert calls == []


def test_F3_an_id_the_address_of_an_edit_cannot_carry_is_refused_with_the_reason() -> None:
    rows: list[list[object]] = [ROOT, ["1/1", 2, "Group", "1"]]
    problems = read_model(import_bytes(rows, [TOTALS_HEADER, [1, 1], [2, 1], [3, 0], [4, 0]]))
    assert not problems.ok
    assert any("cannot contain a slash" in problem for problem in problems.problems)


# --- reading stays bounded (review M2) --------------------------------------------------------


def test_F3_a_stray_cell_far_to_the_right_is_named_once_and_the_import_still_reads() -> None:
    book = load_workbook(io.BytesIO(import_bytes()))
    book["Model"].cell(row=3, column=16384, value="stray")
    out = io.BytesIO()
    book.save(out)
    read = read_model(out.getvalue())
    assert read.ok
    assert read.not_imported == ('the unnamed column XFD of sheet "Model"',)


def test_F3_a_sheet_with_more_cells_than_the_cap_is_refused_with_the_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(workbook_module, "MAX_IMPORT_CELLS", 8)
    read = read_model(import_bytes())
    assert not read.ok
    assert any("holds more than 8 cells" in problem for problem in read.problems)


# --- the map and its log never disagree (review minor 8) --------------------------------------


def _fail_the_log(rig: FrameRig, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(initiative_id: str, changes: object) -> None:
        raise WriteFailed("map_changes.json", "the disk is full", retryable=True)

    monkeypatch.setattr(rig.frame._store, "append_changes", broken)  # noqa: SLF001


def test_S_F6_a_change_whose_log_cannot_be_written_is_not_left_on_the_map(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    _fail_the_log(rig, monkeypatch)
    with pytest.raises(WriteFailed):
        rig.frame.edit_node(initiative_id, "1.1", name="Renamed", why=None, reason="Clearer")
    monkeypatch.undo()
    state = rig.frame.state(initiative_id)
    assert state.map is not None
    assert {n.id: n for n in state.map.nodes}["1.1"].name == "Group 1"
    assert state.map.changes == 0


def test_S_F6_confirming_again_after_a_failed_write_leaves_one_version_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    _fail_the_log(rig, monkeypatch)
    with pytest.raises(WriteFailed):
        rig.frame.confirm_baseline(initiative_id)
    monkeypatch.undo()
    assert rig.frame.state(initiative_id).stage == "review"  # the map was put back as a draft
    rig.frame.confirm_baseline(initiative_id)
    versions = rig.frame._store.read_versions(initiative_id)  # noqa: SLF001
    assert [v.version for v in versions] == ["0.1"]
    assert rig.frame.state(initiative_id).stage == "confirmed"


def test_S_F6_the_records_survive_a_new_service_over_the_same_data(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    rig.frame.edit_node(initiative_id, "1.1", name="Renamed", why=None, reason="Clearer")
    rig.frame.confirm_baseline(initiative_id)
    again = FrameRig(tmp_path)  # same folder, new objects
    state = again.frame.state(initiative_id)
    assert state.stage == "confirmed" and state.versions[0].version == "0.1"
    assert {n.id: n for n in state.map.nodes}["1.1"].name == "Renamed"  # type: ignore[union-attr]
    assert len(again.frame._store.read_changes(initiative_id)) == 2  # noqa: SLF001


# --- ids are never given out twice (review minor 13) ------------------------------------------


def test_FRM17_the_id_of_a_removed_item_is_not_given_to_the_next_one_added(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    first = rig.frame.add_node(initiative_id, "1.1.1", name="One", why="It belongs.")
    first_id = next(n.id for n in first.nodes if n.name == "One")
    rig.frame.remove_node(initiative_id, first_id, reason="Mistake")
    second = rig.frame.add_node(initiative_id, "1.1.1", name="Two", why="It belongs.")
    second_id = next(n.id for n in second.nodes if n.name == "Two")
    assert second_id != first_id


# --- confirm-time structure guard (conformance 6) ---------------------------------------------


def test_DR3_confirming_a_stored_map_that_breaks_the_structure_is_refused(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    stored = rig.frame._store.read_map(initiative_id)  # noqa: SLF001
    assert stored is not None
    broken = stored.model_copy(update={"nodes": [n for n in stored.nodes if n.level != 4]})
    rig.frame._store.write_map(initiative_id, broken)  # noqa: SLF001
    with pytest.raises(StructureRefused, match="four levels"):
        rig.frame.confirm_baseline(initiative_id)
    after: CapabilityMap | None = rig.frame._store.read_map(initiative_id)  # noqa: SLF001
    assert after is not None and after.state == "draft"
    assert rig.frame._store.read_versions(initiative_id) == []  # noqa: SLF001


# --- a unit that does not fit fails the run (review M3) ---------------------------------------


def test_F2_a_unit_that_does_not_fit_fails_the_run_and_no_map_is_kept(tmp_path: Path) -> None:
    nodes: list[dict[str, Any]] = synthetic_nodes()
    nodes[-1] = {**nodes[-1], "name": "x" * 200}
    rig = FrameRig(tmp_path, FakeGateway(result(reply(nodes))))
    initiative_id = rig.new_initiative()
    done = rig.generate(initiative_id)
    assert done.status == "failed" and done.error is not None
    assert "did not fit" in done.error.message and done.error.retryable
    assert [r.verifier for r in done.rejections] == ["schema_valid"]
    state = rig.frame.state(initiative_id)
    assert state.stage == "failed" and state.map is None


def test_F2_a_map_that_appeared_while_the_run_was_going_is_kept_and_not_written_over(
    tmp_path: Path,
) -> None:
    holder: dict[str, Any] = {}

    def import_meanwhile(request: object) -> Any:
        rig = holder["rig"]
        rig.frame.import_model(
            holder["id"], "Equipment loans", "Manufacturing", "m.xlsx", import_bytes()
        )
        return result(reply())

    rig = FrameRig(tmp_path, FakeGateway(import_meanwhile))
    holder["rig"] = rig
    initiative_id = rig.new_initiative()
    holder["id"] = initiative_id
    done = rig.generate(initiative_id)
    assert done.status == "failed" and done.error is not None
    assert "was kept" in done.error.message
    state = rig.frame.state(initiative_id)
    assert state.map is not None and state.map.mode == "imported"


# --- the review bounds (conformance 7) --------------------------------------------------------


def test_AIS06_a_map_outside_the_review_bounds_gives_warnings_and_never_a_failure() -> None:
    nodes = [
        CapabilityNode(
            id=n["id"],
            level=n["level"],
            name=n["name"],
            parent_id=n["parent_id"],
            why=n["why"],
            status="proposed",
            origin="generated",
            basis="Inferred",
            provenance="Automated",
            verification="verified",
            source=NodeSource(kind="run", ref="run-1"),
        )
        for n in synthetic_nodes()
    ]
    bounds = ReviewBounds((5, 9), (3, 6), (3, 8))
    found = size_warnings(nodes, bounds)
    assert any("2 level 2 groups" in text and "5 to 9" in text for text in found)
    assert all("not a failure" in text for text in found)
    assert size_warnings(nodes, None) == []


# --- what depends on the map (conformance 3) --------------------------------------------------


def test_FRM19_one_dependent_unit_is_counted_in_the_singular(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    rig.repository.put_unit(
        initiative_id, make_unit(id="EU-1", kind="evidence_unit", placement={"l3_id": "1.1.1"})
    )
    assert rig.frame.state(initiative_id).stale == ["1 evidence unit placed on the map"]
