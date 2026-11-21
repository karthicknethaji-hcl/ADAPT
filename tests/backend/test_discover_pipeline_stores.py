"""Stories: D2 (analysis keeps what it verified: DIS-08, DIS-09), S-F4 (every unit carries its
evidence fields: FND-09, FND-10), S-F6 (a write is whole or not at all: FND-14, FND-15) and S-F2
(a blank is "Not recorded", never a value made up: FND-06). Every record here is synthetic."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from ai.verifiers.findings import Finding
from discover.assemble import (
    PRECEDENCE_NOT_PROVIDED,
    build_difference_item,
    build_evidence_unit,
    build_flow_unit,
    build_lane_record,
    build_stage_record,
    build_step_unit,
    cited_units,
    creator,
    placement_record,
    step_verification,
    with_placement,
)
from discover.models import PageRecord
from discover.stores import (
    REASON_FAILED,
    REASON_UNREADABLE,
    CallRecord,
    DiscoverStore,
    LanesFile,
    OpenItemRecord,
    OpenItemsFile,
    StagesFile,
    StoredLine,
    StoredPage,
)
from repository.json_store import JsonFileRepository
from repository.models import Unit
from tests.backend.helpers import sequential_ids, ticking_clock

SIX = ("source_id", "location", "basis", "confidence", "provenance", "verification")
CREATOR = creator("p03.extract_evidence_units", 1)


class Rig:
    def __init__(self, tmp_path: Path) -> None:
        self.repository = JsonFileRepository(
            tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids()
        )
        self.id = self.repository.create_initiative("Synthetic loans").id
        self.store = DiscoverStore(self.repository, clock=ticking_clock())


def evidence(
    uid: str = "EU-S1-001-01",
    *,
    mode: str = "text",
    findings: tuple[Finding, ...] = (),
    quote: str = "The borrower submits an equipment loan request",
) -> Unit:
    assert mode in ("text", "vision")
    return build_evidence_unit(
        unit_id=uid,
        source_id="S1",
        page_no=1,
        quote=quote,
        statement_kind="step",
        subject="Borrower",
        variant=None,
        mode="text" if mode == "text" else "vision",
        legal_reference=False,
        line_index=0,
        from_arrow=False,
        call_id="X-S1-001-001",
        temp_id="u-1",
        run_id="run-0001",
        created_by=CREATOR,
        findings=findings,
    )


def test_S_F4_every_stored_live_unit_carries_all_six_fields_and_never_not_recorded() -> None:
    unit = evidence()
    for name in SIX:
        assert getattr(unit, name) not in ("", None, "Not recorded")
    assert unit.origin == "live" and unit.provenance == "Automated"
    assert unit.created_by == "prompt:p03.extract_evidence_units@v1"
    assert unit.kind == "evidence_unit" and unit.id == "EU-S1-001-01"
    assert unit.location == "p. 1" and unit.basis == "Stated"
    extra = unit.model_extra or {}
    assert extra["statement_kind"] == "step"  # the model's kind never collides with the stored kind
    assert extra["confidence_source"] == "rule" and extra["placement"] is None
    assert unit.verification == "verified" and unit.confidence == "High"


def test_S_F4_an_image_read_unit_is_pending_a_check_and_low_whatever_the_model_said() -> None:
    unit = evidence(mode="vision")
    assert unit.verification == "vision_spot_check_pending"
    assert unit.confidence == "Low"


def test_A2_a_rejected_unit_is_stored_rejected_with_its_reason_and_keeps_its_id() -> None:
    finding = Finding("quote_ok", "part 1 of the quote was not found on the cited page, in order")
    unit = evidence("EU-S1-001-02", findings=(finding,), quote="A quote that is not on the page")
    assert unit.verification == "rejected" and unit.id == "EU-S1-001-02"
    assert unit.flags == [
        {"kind": "rejected", "verifier": "quote_ok", "reason": finding.reason},
    ]


def test_S_F2_the_unit_model_refuses_not_recorded_on_a_live_unit() -> None:
    data = evidence().to_json()
    data["basis"] = "Not recorded"
    with pytest.raises(ValidationError):
        Unit.from_json(data)


def test_D2_units_are_written_and_read_back_whole(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.store.replace_units(rig.id, "evidence_unit", [evidence(), evidence("EU-S1-001-02")])
    back = rig.store.units(rig.id, "evidence_unit")
    assert [u.id for u in back] == ["EU-S1-001-01", "EU-S1-001-02"]
    assert (back[0].model_extra or {})["line_index"] == 0


def test_D2_the_placement_is_stored_with_the_map_version_it_was_made_against() -> None:
    unit = with_placement(
        evidence(),
        placement_record(
            l3_id="1.1.1",
            l3_confidence="High",
            l3_reason="The unit names the capability",
            l4_ids=["1.1.1.1"],
            l4_confidence="Medium",
            unplaced_reason=None,
            map_version="0.1",
        ),
    )
    placement = (unit.model_extra or {})["placement"]
    assert isinstance(placement, dict)
    assert placement["map_version"] == "0.1" and placement["l3_id"] == "1.1.1"
    assert placement["l4_ids"] == ["1.1.1.1"]
    assert unit.verification == "verified"  # nothing else changed


def test_D2_a_step_rests_on_its_first_unit_and_is_pending_when_it_cites_an_unchecked_image() -> (
    None
):
    text_unit, image_unit = evidence(), evidence("EU-S1-001-02", mode="vision")
    assert step_verification((), [text_unit]) == "verified"
    assert step_verification((), [text_unit, image_unit]) == "vision_spot_check_pending"
    assert step_verification((Finding("lane_in_list", "x"),), [text_unit]) == "rejected"
    step = build_step_unit(
        step_id="ST-01",
        temp_id="t-1",
        label="submits an equipment loan request",
        first_unit=text_unit,
        unit_ids=[text_unit.id],
        basis="Stated",
        confidence="High",
        lane_name="Borrower",
        lane_id="LN-01",
        stage_name="Request",
        stage_id="STG-01",
        variant=None,
        position="placed",
        dispute_note=None,
        is_control=False,
        control_unit_id=None,
        question_hint=None,
        verification="verified",
        findings=(),
        run_id="run-0001",
        created_by=creator("p03.extract_steps", 1),
    )
    assert (step.source_id, step.location, step.excerpt) == ("S1", "p. 1", text_unit.excerpt)
    extra = step.model_extra or {}
    assert extra["lane_id"] == "LN-01" and extra["unit_ids"] == [text_unit.id]
    for name in SIX:
        assert getattr(step, name) not in ("", None, "Not recorded")


def test_D2_a_live_flow_follows_its_order_unit_and_says_its_confidence_is_rule_derived() -> None:
    order = evidence("EU-S1-001-03")
    flow = build_flow_unit(
        from_step="ST-01",
        to_step="ST-02",
        flow_unit_id="FL-ST-01-ST-02",
        order_unit=order,
        confidence="Medium",
        variant=None,
        run_id="run-0001",
        created_by=creator("p03.extract_steps", 1),
    )
    assert flow.kind == "process_flow" and flow.id == "FL-ST-01-ST-02"
    assert (flow.source_id, flow.location, flow.excerpt) == ("S1", "p. 1", order.excerpt)
    assert flow.basis == "Stated" and flow.confidence == "Medium" and flow.provenance == "Automated"
    assert (flow.model_extra or {})["confidence_source"] == "rule"
    assert flow.verification == "verified"
    pending = build_flow_unit(
        from_step="ST-01",
        to_step="ST-02",
        flow_unit_id="FL-ST-01-ST-02",
        order_unit=evidence("EU-S1-001-04", mode="vision"),
        confidence="High",
        variant=None,
        run_id="run-0001",
        created_by=creator("p03.extract_steps", 1),
    )
    assert pending.verification == "vision_spot_check_pending"


def test_D2_a_difference_is_labelled_precedence_not_provided_and_never_resolved() -> None:
    units = {u.id: u for u in (evidence(), evidence("EU-S1-001-02"))}
    item = build_difference_item(
        item_id="OI-DF-01",
        topic="return deadline",
        cited=cited_units(["EU-S1-001-01", "EU-S1-001-02"], units),
        unit_a="EU-S1-001-01",
        unit_b="EU-S1-001-02",
        what_differs="The two units give different deadlines",
        precedence_note="no rank is set",
        severity_proposal="Medium",
        severity_criteria="Affects a time limit",
        interpretation="The practice may differ between documents",
        created_by=creator("p07.derive_open_items", 1),
        run_id="run-0001",
    )
    assert item.precedence == PRECEDENCE_NOT_PROVIDED == "precedence not provided"
    assert item.current_per_precedence == "none" and item.status == "open"
    assert [c.unit_id for c in item.cited] == ["EU-S1-001-01", "EU-S1-001-02"]
    with pytest.raises(ValidationError):
        OpenItemRecord.model_validate({**item.model_dump(), "current_per_precedence": "a"})


def test_D2_stages_lanes_and_items_round_trip_and_a_missing_file_is_none_not_an_error(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    assert rig.store.read_stages(rig.id) is None and rig.store.read_lanes(rig.id) is None
    assert rig.store.read_open_items(rig.id).items == []
    stage = build_stage_record(
        stage_id="STG-01",
        temp_id="s-1",
        name="Request",
        name_origin="source wording",
        basis="Stated",
        confidence="High",
        why="The source names it",
        unit_ids=["EU-S1-001-01"],
        findings=(),
        created_by=creator("p03.propose_stages_and_lanes", 1),
        run_id="run-0001",
    )
    bad_lane = build_lane_record(
        lane_id="LN-02",
        temp_id="l-2",
        name="Nobody",
        unit_ids=["EU-S1-001-01"],
        findings=(Finding("lane_name_is_substring_of_a_cited_unit", "not exact words"),),
        created_by=creator("p03.propose_stages_and_lanes", 1),
        run_id="run-0001",
    )
    good_lane = build_lane_record(
        lane_id="LN-01",
        temp_id="l-1",
        name="Borrower",
        unit_ids=["EU-S1-001-01"],
        findings=(),
        created_by=creator("p03.propose_stages_and_lanes", 1),
        run_id="run-0001",
    )
    rig.store.write_stages(rig.id, StagesFile(stages=[stage]))
    rig.store.write_lanes(rig.id, LanesFile(lanes=[good_lane, bad_lane]))
    rig.store.write_open_items(rig.id, OpenItemsFile(items=[]))
    stages, lanes = rig.store.read_stages(rig.id), rig.store.read_lanes(rig.id)
    assert stages is not None and lanes is not None
    assert stages.stages[0].verification == "verified"
    assert [lane.verification for lane in lanes.lanes] == ["verified", "rejected"]
    assert lanes.lanes[1].reasons and lanes.lanes[0].confidence == "Not recorded"


def test_D1_the_acknowledgement_of_unread_pages_records_who_and_when(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    assert rig.store.read_state(rig.id).unread_acknowledged is None
    rig.store.acknowledge_unread(rig.id, {"S1": [3, 1, 3]})
    ack = rig.store.read_state(rig.id).unread_acknowledged
    assert ack is not None and ack.by == "local" and ack.pages == {"S1": [1, 3]}
    assert ack.at.endswith("Z")


def test_D2_state_keeps_run_ids_calls_and_completed_stages_without_duplicates(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    rig.store.record_run(rig.id, "run-0001")
    rig.store.record_run(rig.id, "run-0001")
    rig.store.record_calls(
        rig.id,
        [
            CallRecord(
                call_id="X-S1-001-002",
                source_id="S1",
                pages=[1, 2],
                status="done",
                run_id="run-0001",
            ),
            CallRecord(
                call_id="X-S1-003-004",
                source_id="S1",
                pages=[3, 4],
                status="failed",
                reason=REASON_FAILED,
                run_id="run-0001",
            ),
        ],
    )
    rig.store.record_calls(
        rig.id,
        [
            CallRecord(
                call_id="X-S1-003-004",
                source_id="S1",
                pages=[3, 4],
                status="done",
                run_id="run-0002",
            )
        ],
    )
    rig.store.mark_complete(rig.id, "assembled", fingerprint="abc")
    rig.store.mark_complete(rig.id, "assembled", fingerprint="abc")
    rig.store.mark_complete(rig.id, "linked", map_version="0.1")
    state = rig.store.read_state(rig.id)
    assert state.run_ids == ["run-0001"]
    assert [(c.call_id, c.status, c.run_id) for c in state.calls] == [
        ("X-S1-001-002", "done", "run-0001"),
        ("X-S1-003-004", "done", "run-0002"),
    ]
    assert state.completed == ["assembled", "linked"]
    assert state.inputs_fingerprint == "abc" and state.map_version == "0.1"


def page(
    no: int, *, status: str = "read", reason: str | None = None, mode: str = "text"
) -> StoredPage:
    assert status in ("read", "not_read") and mode in ("text", "vision")
    return StoredPage(
        page_no=no,
        mode="text" if mode == "text" else "vision",
        status="read" if status == "read" else "not_read",
        reason=reason,
        lines=[StoredLine(text=f"Line of page {no}", kind="text")],
        serialiser_version="serialise-1",
    )


def test_D1_pages_are_stored_in_page_order_and_replaced_by_number(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.store.put_pages(rig.id, "S1", [page(10), page(2)])
    rig.store.put_pages(rig.id, "S1", [page(2, status="not_read", reason=REASON_FAILED)])
    file = rig.store.read_page_text(rig.id)
    assert [p.page_no for p in file.ordered("S1")] == [2, 10]
    second = file.page("S1", 2)
    assert second is not None and second.status == "not_read" and second.text == "Line of page 2"
    assert file.page("S1", 3) is None and file.page("S9", 1) is None


def test_D1_not_read_pages_come_from_the_inventory_and_from_what_failed_and_are_not_stored(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    inventory = {
        "S1": [
            PageRecord(page_no=1, text_chars=50, kind="text", image_count=0, largest_image_share=0),
            PageRecord(
                page_no=2, text_chars=0, kind="unreadable", image_count=0, largest_image_share=0
            ),
        ]
    }
    rig.store.put_pages(
        rig.id,
        "S1",
        [
            page(1, status="not_read", reason=REASON_FAILED),
            page(3, status="not_read", reason=REASON_UNREADABLE, mode="vision"),
            page(4),
        ],
    )
    result = rig.store.not_read_pages(rig.id, inventory)
    assert result.unreadable == {"S1": [2, 3]}
    assert result.failed == {"S1": [1]}
    # Nothing about Not Read is stored as an open item (DIS-42).
    assert rig.store.read_open_items(rig.id).items == []
