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
    assert any("or contain a slash" in problem for problem in problems.problems)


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


# --- the badge says what the screen holds (conformance 1; FND-07, non-negotiable 4) -----------


def _node(node_id: str, origin: str) -> CapabilityNode:
    return CapabilityNode(
        id=node_id,
        level=2,
        name=f"Item {node_id}",
        parent_id="1",
        why=None,
        status="supplied" if origin == "supplied" else "refined",
        origin=origin,
        basis="Stated" if origin == "supplied" else "Inferred",
        provenance="Manual" if origin == "supplied" else "Edited",
        verification="Not recorded",
        source=NodeSource(kind="file", ref="m.xlsx"),
    )


def test_S_F3_a_supplied_map_has_no_badge_until_a_live_refine_run_has_added_to_it() -> None:
    supplied = CapabilityMap(
        version=None, state="draft", mode="imported", nodes=[_node("1.1", "supplied")]
    )
    assert FrameService._badge(False, supplied) is None  # noqa: SLF001
    refined = supplied.model_copy(update={"nodes": [*supplied.nodes, _node("1.2", "generated")]})
    assert FrameService._badge(False, refined) == "live"  # noqa: SLF001


def test_S_F3_the_reference_initiative_keeps_its_badge_and_a_generated_map_is_live() -> None:
    generated = CapabilityMap(version=None, state="draft", mode="generated", nodes=[])
    assert FrameService._badge(True, generated) == "reference"  # noqa: SLF001
    assert FrameService._badge(False, generated) == "live"  # noqa: SLF001
    assert FrameService._badge(False, None) is None  # noqa: SLF001


# --- the second review (code review of 42280a1..36b03e4) ----------------------------------------


def test_A5_a_split_or_merge_card_says_how_many_existing_items_it_removes() -> None:
    from frame import refine
    from tests.backend.frame_support import new_item
    from tests.backend.test_frame_refine import cap_nodes, stored

    nodes = cap_nodes()
    split = stored(
        "split",
        targets=("1.1.1",),
        new_nodes=(new_item("new-1", 3, "Receive", "1.1"), new_item("new-2", 3, "Validate", "1.1")),
    )
    _, detail = refine.describe_proposal(nodes, split)
    assert detail.endswith("The 2 existing items below it will be removed.")
    merge = stored(
        "merge",
        targets=("1.1.1", "1.1.2"),
        new_nodes=(new_item("new-1", 3, "Receive and validate", "1.1"),),
    )
    _, merged = refine.describe_proposal(nodes, merge)
    assert merged.endswith("The 4 existing items below them will be removed.")


def test_S_F6_a_confirm_whose_log_cannot_be_written_leaves_no_version_record_and_no_baseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    _fail_the_log(rig, monkeypatch)
    with pytest.raises(WriteFailed):
        rig.frame.confirm_baseline(initiative_id)
    monkeypatch.undo()
    state = rig.frame.state(initiative_id)
    assert state.versions == [] and state.map is not None and state.map.from_baseline is False
    assert rig.frame.export_xlsx(initiative_id)  # a draft exports as a draft, with no baseline


def test_S_F6_a_restore_that_also_fails_is_logged_and_the_first_error_is_raised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    real_write = rig.frame._store.write_map  # noqa: SLF001
    calls: list[int] = []

    def flaky(initiative: str, capability_map: CapabilityMap) -> None:
        calls.append(1)
        if len(calls) >= 2:  # the first write is the change; the second is the putting back
            raise WriteFailed("capability_map.json", "the disk is full", retryable=True)
        real_write(initiative, capability_map)

    monkeypatch.setattr(rig.frame._store, "write_map", flaky)  # noqa: SLF001
    _fail_the_log(rig, monkeypatch)
    with caplog.at_level("ERROR"), pytest.raises(WriteFailed, match="map_changes"):
        rig.frame.edit_node(initiative_id, "1.1", name="Renamed", why=None, reason="Clearer")
    assert "could not be put back" in caplog.text


def test_A5_a_request_with_a_pasted_no_break_space_is_taken_as_text() -> None:
    cleaned = FrameService._clean_message("Add a step\u00a0after\u2009approval")  # noqa: SLF001
    assert cleaned == "Add a step after approval"
    with pytest.raises(Exception, match="cannot be shown"):
        FrameService._clean_message("bell \x07")  # noqa: SLF001


def test_F3_an_id_that_is_a_dot_segment_is_refused_because_an_address_cannot_carry_it() -> None:
    rows: list[list[object]] = [ROOT, ["..", 2, "Group", "1"]]
    problems = read_model(import_bytes(rows, [TOTALS_HEADER, [1, 1], [2, 1], [3, 0], [4, 0]]))
    assert not problems.ok
    assert any("cannot be . or .." in problem for problem in problems.problems)


class _SpyLock:
    """An RLock that records which threads entered it."""

    def __init__(self) -> None:
        import threading

        self._lock = threading.RLock()
        self.threads: list[str] = []

    def __enter__(self) -> _SpyLock:
        self._lock.acquire()
        import threading

        self.threads.append(threading.current_thread().name)
        return self

    def __exit__(self, *exc: object) -> None:
        self._lock.release()


def test_F2_the_saving_step_takes_the_service_lock_so_an_import_cannot_slip_between(
    tmp_path: Path,
) -> None:
    import threading

    # The service passes its own lock to the pipeline when it starts a run. Which threads enter it
    # tells whether the run's own thread (the saving step) went through it as well as the caller.
    rig = FrameRig(tmp_path)
    spy = _SpyLock()
    rig.frame._lock = spy  # type: ignore[assignment]  # noqa: SLF001
    rig.generated()
    me = threading.current_thread().name
    assert me in spy.threads  # start_generation
    assert any(name != me for name in spy.threads)  # the run's thread, saving the map


def test_A4_a_pdf_that_cannot_be_laid_out_says_what_failed_and_that_nothing_changed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from frame.errors import PdfFailed

    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    rig.frame.confirm_baseline(initiative_id)

    def boom(*args: object, **kwargs: object) -> bytes:
        raise RuntimeError("layout exploded on some text")

    monkeypatch.setattr("frame.service.build_pdf", boom)
    with pytest.raises(PdfFailed, match="Nothing was changed"):
        rig.frame.export_pdf(initiative_id)
    assert rig.frame.export_xlsx(initiative_id)  # the Excel download still holds the same map


# --- the third review ----------------------------------------------------------------------------


def test_A4_a_failure_to_take_back_the_version_record_is_logged_apart_from_the_map(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    _fail_the_log(rig, monkeypatch)

    def cannot(initiative: str, version: str) -> None:
        raise WriteFailed("map_versions.json", "the disk is full", retryable=True)

    monkeypatch.setattr(rig.frame._store, "remove_version", cannot)  # noqa: SLF001
    with caplog.at_level("ERROR"), pytest.raises(WriteFailed, match="map_changes"):
        rig.frame.confirm_baseline(initiative_id)
    assert "could not be taken back" in caplog.text
    assert "could not be put back" not in caplog.text  # the map itself was put back


def test_A5_zero_width_characters_pasted_with_a_request_are_dropped() -> None:
    text = "Add​ a­ step﻿ after⁠ approval"
    assert FrameService._clean_message(text) == "Add a step after approval"  # noqa: SLF001


def test_F3_a_single_dot_is_refused_as_an_id_like_two() -> None:
    rows: list[list[object]] = [ROOT, [".", 2, "Group", "1"]]
    problems = read_model(import_bytes(rows, [TOTALS_HEADER, [1, 1], [2, 1], [3, 0], [4, 0]]))
    assert not problems.ok
    assert any("cannot be . or .." in problem for problem in problems.problems)


def test_A5_the_suggested_requests_are_read_once_and_a_first_failure_is_not_kept(
    tmp_path: Path,
) -> None:
    from types import SimpleNamespace

    from ai.prompt_loader import PromptError

    class Flaky:
        calls = 0

        def load(self, prompt_id: str) -> Any:
            self.calls += 1
            if self.calls == 1:
                raise PromptError("not readable yet")
            return SimpleNamespace(
                meta={"suggested_prompt_chips": ["A", "B", 3]}, forbidden_terms=()
            )

    library = Flaky()
    rig = FrameRig(tmp_path)
    rig.frame._library = library  # type: ignore[assignment]  # noqa: SLF001
    assert rig.frame._suggestions() == []  # noqa: SLF001
    assert rig.frame._suggestions() == ["A", "B"]  # noqa: SLF001
    assert rig.frame._suggestions() == ["A", "B"]  # noqa: SLF001
    assert library.calls == 2  # the failure was retried once; the answer was then kept


def test_S_F6_the_state_reads_the_change_log_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    rig.frame.edit_node(initiative_id, "1.1", name="Renamed", why=None, reason="Clearer")
    store = rig.frame._store  # noqa: SLF001
    real = store.read_changes
    reads: list[int] = []

    def counting(initiative: str) -> Any:
        reads.append(1)
        return real(initiative)

    monkeypatch.setattr(store, "read_changes", counting)
    rig.frame.state(initiative_id)
    assert len(reads) == 1


def test_S_F3_a_download_of_a_supplied_map_that_holds_live_items_says_live_like_the_screen(
    tmp_path: Path,
) -> None:
    from frame.pdf import _band  # noqa: PLC2701

    rig = FrameRig(tmp_path)
    initiative_id = rig.new_initiative("Imported")
    rig.frame.import_model(initiative_id, "Imported", "Insurance", "m.xlsx", import_bytes())
    plain = rig.frame._export(initiative_id)  # noqa: SLF001
    assert plain.about.mode_badge == "Not applicable" and plain.about.live_items is False
    stored = rig.frame._store.read_map(initiative_id)  # noqa: SLF001
    assert stored is not None
    added = _node("1.9", "generated").model_copy(update={"level": 4, "parent_id": "1.1.1"})
    rig.frame._store.write_map(  # noqa: SLF001
        initiative_id, stored.model_copy(update={"nodes": [*stored.nodes, added]})
    )
    export = rig.frame._export(initiative_id)  # noqa: SLF001
    assert export.about.mode_badge == "Live" and export.about.live_items is True
    lead, rest = _band(export.about, "Not confirmed", "", "")
    assert lead == "Supplied model, with items added by Refine with AI."
    assert "Not validated" in rest


# --- a reply that fails its checks is thrown away and the model is asked again ------------------


def _reply_with(mutate: Any) -> str:
    import json

    value = json.loads(reply())
    mutate(value)
    return json.dumps(value)


def _stray_comma(value: dict[str, Any]) -> None:
    value["nodes"][1]["parent_id"] = "1,"  # one stray character in one item, as a model does


def _excluded_term(value: dict[str, Any]) -> None:
    value["notes"] = ["Nothing about big rocks was added."]


def test_F2_a_reply_with_one_stray_character_is_not_repaired_the_model_is_asked_again(
    tmp_path: Path,
) -> None:
    gateway = FakeGateway(result(_reply_with(_stray_comma)), result(reply()))
    rig = FrameRig(tmp_path, gateway)
    initiative_id = rig.new_initiative()
    done = rig.generate(initiative_id)
    assert done.status == "completed" and done.kept == 15
    assert len(gateway.requests) == 2
    assert any("asked again (attempt 2 of 3)" in warning for warning in done.warnings)
    assert any("parent_id" in warning for warning in done.warnings)
    assert [f.call for f in done.parse_failures] == [1]  # the first reply is on the record
    state = rig.frame.state(initiative_id)
    assert state.map is not None and len(state.map.nodes) == 15


def test_F2_a_reply_holding_an_excluded_term_is_thrown_away_and_the_model_is_asked_again(
    tmp_path: Path,
) -> None:
    gateway = FakeGateway(result(_reply_with(_excluded_term)), result(reply()))
    rig = FrameRig(tmp_path, gateway)
    initiative_id = rig.new_initiative()
    done = rig.generate(initiative_id)
    assert done.status == "completed" and len(gateway.requests) == 2
    assert any("big rocks" in warning for warning in done.warnings)
    state = rig.frame.state(initiative_id)
    assert state.map is not None and state.map.notes == ["A note."]


def test_F2_when_every_ask_fails_the_run_fails_names_the_item_and_keeps_nothing(
    tmp_path: Path,
) -> None:
    gateway = FakeGateway(result(_reply_with(_stray_comma)))  # the same bad reply every time
    rig = FrameRig(tmp_path, gateway)
    initiative_id = rig.new_initiative()
    done = rig.generate(initiative_id)
    assert done.status == "failed" and done.error is not None
    assert len(gateway.requests) == 3
    assert "(id 1.1)" in done.error.message and "asked 3 times" in done.error.message
    assert rig.frame.state(initiative_id).map is None
