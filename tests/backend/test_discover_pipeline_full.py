"""Stories: D2 (analysis in five named stages, partial and retry: DIS-08, DIS-09, DIS-42), D3 (the
process map is stored, handovers and control points are not: DIS-10 to DIS-12), A2 and A4 (rejected,
never repaired; failure is visible: AIS-08, AIS-13), AIS-12 (partial), S-F4 (every unit carries its
evidence fields: FND-09, FND-10), R1 (live AI off for data not known to be synthetic) and V6 (no
precedence is given: "precedence not provided"). The whole pipeline, stages 1 to 5, through the
service the routes will call. Every page and every reply is synthetic."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest

from discover.pipeline import (
    REFUSED_CHANGED,
    REFUSED_COMPLETED,
    STAGE_NAMES,
)
from repository.errors import WriteFailed
from repository.models import Unit
from tests.backend.discover_support import (
    S1_PDF,
    S2_PDF,
    S3_PDF,
    DiscoverRig,
    ScriptedGateway,
    difference,
    items_reply,
    link_reply,
    not_supplied,
    placement,
    stages_reply,
    steps_reply,
)
from tests.backend.test_discover_pages import make_pdf
from tests.backend.test_discover_pipeline_steps import (
    S1_UNITS,
    STAGES,
    U_APPROVAL,
    U_ISSUE,
    U_REQUEST,
    U_RETURN,
    U_SEGREGATION,
    good_steps,
)
from tests.backend.test_discover_pipeline_units import S2_REPLY, S3_REPLY

U_QUICK = "EU-S2-001-01"
SIX = ("source_id", "location", "basis", "confidence", "provenance", "verification")


def good_link() -> str:
    return link_reply(
        [
            placement(U_REQUEST, "1.1.1", l4="1.1.1.1"),
            placement(U_APPROVAL, "1.1.1"),
            placement(U_ISSUE, "1.1.2"),
            placement(U_SEGREGATION, "1.1.2"),
            placement(U_RETURN, "1.2.1"),
            placement(U_QUICK, None, reason="It is about no single capability"),
        ]
    )


def good_items() -> str:
    return items_reply(
        [not_supplied("LF-1", [U_ISSUE], disposition="Needed")],
        [difference(U_RETURN, U_QUICK)],
    )


def scripted(
    tmp_path: Path,
    *,
    link: list[str] | None = None,
    items: list[str] | None = None,
    steps: str | None = None,
    gateway: ScriptedGateway | None = None,
    extra_synthetic: tuple[bytes, ...] = (),
    prompt_dir: Path | None = None,
) -> DiscoverRig:
    gateway = gateway or ScriptedGateway()
    gateway.script("p03.extract_evidence_units", S1_UNITS, S2_REPLY, S3_REPLY)
    gateway.script("p03.propose_stages_and_lanes", STAGES)
    gateway.script("p03.extract_steps", steps or steps_reply(good_steps()))
    gateway.script("p06.map_units_to_capabilities", *(link or [good_link()]))
    gateway.script("p07.derive_open_items", *(items or [good_items()]))
    rig = (
        DiscoverRig(tmp_path, gateway, extra_synthetic=extra_synthetic)
        if prompt_dir is None
        else DiscoverRig(tmp_path, gateway, extra_synthetic=extra_synthetic, prompt_dir=prompt_dir)
    )
    rig.confirm_baseline()
    rig.add(S1_PDF)
    rig.add(S2_PDF)
    rig.add(S3_PDF, role="Target")
    return rig


def extra(unit: Any) -> dict[str, Any]:
    return dict(unit.model_extra or {})


def test_D2_the_whole_analysis_runs_in_the_five_named_stages_and_completes(tmp_path: Path) -> None:
    rig = scripted(tmp_path)
    started = rig.analysis.start(rig.id)
    assert [s.name for s in started.stages] == list(STAGE_NAMES)
    assert started.pipeline == "P-03" and started.mode == "live"
    run = rig.finish(started.run_id)
    assert run.status == "completed", run.error
    assert [s.status for s in run.stages] == ["done"] * 5
    assert {p.id for p in run.prompts} == {
        "p03.extract_evidence_units",
        "p03.propose_stages_and_lanes",
        "p03.extract_steps",
        "p06.map_units_to_capabilities",
        "p07.derive_open_items",
    }
    assert run.counts.rejected == 0 and run.counts.proposed == run.counts.verified
    assert run.kept is not None and run.kept <= (run.counts.verified or 0)
    assert rig.analysis.refusal(rig.id) == REFUSED_COMPLETED


def test_D3_the_process_map_is_stored_and_handovers_and_control_points_are_not(
    tmp_path: Path,
) -> None:
    rig = scripted(tmp_path)
    run = rig.analyse()
    assert run.status == "completed", run.error
    steps = rig.units("process_step")
    flows = rig.units("process_flow")
    assert [s.id for s in steps] == ["ST-01", "ST-02", "ST-03", "ST-04"]
    assert [f.id for f in flows] == ["FL-ST-01-ST-02", "FL-ST-02-ST-03", "FL-ST-03-ST-04"]
    stages, lanes = rig.store.read_stages(rig.id), rig.store.read_lanes(rig.id)
    assert stages is not None and lanes is not None
    assert [s.id for s in stages.stages] == ["STG-01", "STG-02", "STG-03"]
    assert [lane.id for lane in lanes.lanes] == ["LN-01", "LN-02", "LN-03"]
    folder = rig.data_dir / "initiatives" / rig.id
    stored = sorted(p.stem for p in (folder / "units").glob("*.json"))
    assert stored == ["evidence_unit", "process_flow", "process_step"]
    records = sorted(p.stem for p in (folder / "records").glob("*.json"))
    assert records == [
        "discover_state",
        "lanes",
        "open_items",
        "pages",
        "page_text",
        "sources",
        "stages",
    ] or set(records) >= {"stages", "lanes", "open_items", "discover_state", "page_text"}
    assert not any("handover" in name or "control" in name for name in [*stored, *records])
    # Control: the step proposed as a control carries the flag, nothing is derived here.
    assert extra(steps[2])["is_control"] is True
    state = rig.store.read_state(rig.id)
    assert set(state.completed) == {"assembled", "linked", "items"}
    assert state.map_version == "0.1" and state.run_ids == [run.run_id]


def test_S_F4_every_stored_live_unit_carries_all_six_fields_and_never_not_recorded(
    tmp_path: Path,
) -> None:
    rig = scripted(tmp_path)
    rig.analyse()
    for kind in ("evidence_unit", "process_step", "process_flow"):
        for unit in rig.units(kind):
            for name in SIX:
                assert getattr(unit, name) not in ("", None, "Not recorded"), (unit.id, name)
            assert unit.origin == "live" and unit.provenance == "Automated"
            assert unit.created_by.startswith("prompt:p0")
    raw = (rig.data_dir / "initiatives" / rig.id / "units" / "evidence_unit.json").read_text(
        "utf-8"
    )
    assert "Not recorded" not in raw


def test_D2_each_unit_is_placed_with_the_map_version_it_was_made_against(tmp_path: Path) -> None:
    rig = scripted(tmp_path)
    run = rig.analyse()
    assert run.status == "completed", run.error
    units = {u.id: u for u in rig.units()}
    request = extra(units[U_REQUEST])["placement"]
    assert request["l3_id"] == "1.1.1" and request["l4_ids"] == ["1.1.1.1"]
    assert request["map_version"] == "0.1" and request["l3_confidence"] == "High"
    quick = extra(units[U_QUICK])["placement"]
    assert quick["l3_id"] is None and quick["unplaced_reason"] == "It is about no single capability"
    assert quick["map_version"] == "0.1"
    # The Target unit is not an input of the link, so it has no placement.
    assert extra(units["EU-S3-001-01"])["placement"] is None
    (request_sent,) = rig.gateway.calls("p06.map_units_to_capabilities")
    assert '"id":"1.1.1.1"' in request_sent.user_text  # level 4 nodes are sent
    assert '"id":"1.1"' not in request_sent.user_text  # level 2 is not
    assert "manager approval" not in request_sent.user_text


def test_A2_a_placement_that_fails_its_checks_is_rejected_and_the_unit_is_left_unplaced(
    tmp_path: Path,
) -> None:
    bad = link_reply(
        [
            placement(U_REQUEST, "1.1.1", l4="1.2.1.1"),  # a level 4 of another level 3
            placement(U_APPROVAL, "1.1.1"),
            placement(U_APPROVAL, "1.1.2"),  # a second placement for the same unit
            placement(U_ISSUE, None, l4="1.1.2.1"),  # a level 4 with no level 3
            placement(U_SEGREGATION, "1.1"),  # not a level 3
            placement(U_RETURN, "9.9.9"),  # not on the map
            placement(U_QUICK, None, reason="It is about no single capability"),
        ]
    )
    rig = scripted(tmp_path, link=[bad])
    run = rig.analyse()
    assert run.status == "completed", run.error
    units = {u.id: u for u in rig.units()}
    for unit_id in (U_REQUEST, U_APPROVAL, U_ISSUE, U_SEGREGATION, U_RETURN):
        assert extra(units[unit_id])["placement"] is None, unit_id
        assert units[unit_id].verification == "verified"  # the unit stays; only its link is refused
    assert extra(units[U_QUICK])["placement"] is not None
    rejected = {(r.unit, r.verifier) for r in run.rejections}
    assert (U_REQUEST, "one_parent") in rejected
    assert (U_APPROVAL, "units_accounted") in rejected
    assert (U_ISSUE, "l4_requires_l3") in rejected
    assert (U_RETURN, "id_resolves") in rejected


def test_A4_a_link_reply_for_a_unit_not_supplied_fails_the_ask_and_the_run_names_the_rule(
    tmp_path: Path,
) -> None:
    invented = link_reply([placement("EU-S9-001-01", "1.1.1")])
    gateway = ScriptedGateway(strict=False)
    rig = scripted(tmp_path, link=[invented], gateway=gateway)
    run = rig.analyse()
    assert run.status == "failed" and run.error is not None
    assert run.error.kind == "reply_rejected" and run.error.retryable
    assert "units_accounted" in run.error.message and "3 asks" in run.error.message
    assert len(gateway.calls("p06.map_units_to_capabilities")) == 3
    # The process map built before is kept.
    assert len(rig.units("process_step")) == 4
    assert rig.store.read_state(rig.id).completed == ["assembled"]


def test_V6_every_stored_difference_says_precedence_not_provided_and_a_precedence_is_rejected(
    tmp_path: Path,
) -> None:
    items = items_reply(
        [
            not_supplied("LF-1", [U_ISSUE], disposition="Decide"),
            not_supplied("Form that no unit names", [U_ISSUE]),
        ],
        [
            difference(U_RETURN, U_QUICK),
            difference(U_RETURN, U_QUICK, topic="again", precedence="a"),
            difference(U_RETURN, U_RETURN, topic="same unit"),
        ],
    )
    rig = scripted(tmp_path, items=[items])
    run = rig.analyse()
    assert run.status == "completed", run.error
    stored = rig.store.read_open_items(rig.id).items
    assert [(i.id, i.kind) for i in stored] == [
        ("OI-NS-01", "Not Supplied"),
        ("OI-DF-01", "Difference"),
    ]
    ns, df = stored
    assert ns.name == "LF-1" and ns.disposition_proposal == "Decide" and ns.disposition is None
    assert [(c.unit_id, c.source_id, c.location) for c in ns.cited] == [(U_ISSUE, "S1", "p. 2")]
    assert df.precedence == "precedence not provided" and df.current_per_precedence == "none"
    assert (df.unit_a, df.unit_b) == (U_RETURN, U_QUICK) and df.severity_proposal == "Medium"
    assert df.created_by == "prompt:p07.derive_open_items@v1" and df.status == "open"
    rejected = {(r.unit, r.verifier) for r in run.rejections}
    assert ("NS-2", "name_appears_in_cited_unit") in rejected
    assert ("DF-2", "precedence_inputs_present") in rejected
    assert ("DF-2", "precedence_matches_table") in rejected
    assert ("DF-3", "two_distinct_units") in rejected
    (request,) = rig.gateway.calls("p07.derive_open_items")
    assert '"issue":"Not provided"' in request.user_text
    assert "manager approval" in request.user_text  # open items read the units of every role
    # Not Read and Outside the Map are derived on read: no such item is stored.
    assert {i.kind for i in stored} <= {"Not Supplied", "Difference"}


def test_D2_a_second_run_after_a_failure_runs_only_what_is_missing_and_keeps_every_id(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway()
    rig = scripted(tmp_path, link=["bad", "bad", "bad", good_link()], gateway=gateway)
    first = rig.analyse()
    assert first.status == "failed"
    before = {kind: [u.id for u in rig.units(kind)] for kind in ("evidence_unit", "process_step")}
    again = rig.analyse()
    assert again.status == "completed", again.error
    # Only p06 was asked again (then p07 for the first time): no page, unit, stage or step call.
    assert len(gateway.calls("p03.extract_evidence_units")) == 3
    assert len(gateway.calls("p03.propose_stages_and_lanes")) == 1
    assert len(gateway.calls("p03.extract_steps")) == 1
    assert len(gateway.calls("p06.map_units_to_capabilities")) == 4
    assert len(gateway.calls("p07.derive_open_items")) == 1
    after = {kind: [u.id for u in rig.units(kind)] for kind in ("evidence_unit", "process_step")}
    assert after == before
    assert rig.store.read_state(rig.id).run_ids == [first.run_id, again.run_id]
    assert [c["pages"] for c in rig.run_files(again.run_id)["result"]["calls"]] == []


def test_AIS_12_cancel_during_linking_keeps_the_process_map_and_says_partial(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway()
    rig = scripted(tmp_path, gateway=gateway)
    started = rig.analysis.start(rig.id)

    def cancel(request: Any) -> None:
        if request.prompt_id == "p06.map_units_to_capabilities":
            rig.runs.cancel(rig.id, started.run_id)

    gateway.after_call = cancel
    run = rig.finish(started.run_id)
    assert run.status == "partial", run.error
    assert [s.status for s in run.stages] == ["done", "done", "done", "stopped", "not_run"]
    assert run.kept is not None and run.kept > 0
    assert len(rig.units("process_step")) == 4
    assert rig.store.read_state(rig.id).completed == ["assembled"]
    assert (
        extra(rig.units()[0])["placement"] is None
    )  # the reply that came after Cancel is not used
    # Retry links and finds the items.
    gateway.after_call = None
    gateway.script("p06.map_units_to_capabilities", good_link())
    again = rig.analyse()
    assert again.status == "completed", again.error
    assert extra(rig.units()[0])["placement"] is not None


def test_D2_sources_added_after_the_map_was_built_refuse_a_second_full_run(tmp_path: Path) -> None:
    extra_pdf = make_pdf("Another made-up page about a loan form and its register entry.")
    rig = scripted(tmp_path, link=["bad", "bad", "bad"], extra_synthetic=(extra_pdf,))
    assert rig.analyse().status == "failed"
    assert rig.analysis.refusal(rig.id) is None  # a Retry is allowed
    rig.add("late.pdf", extra_pdf)
    assert rig.analysis.refusal(rig.id) == REFUSED_CHANGED
    assert "second full run is not available" in REFUSED_CHANGED


def test_R1_the_run_records_how_many_sources_were_not_synthetic_and_whether_the_switch_was_on(
    tmp_path: Path,
) -> None:
    rig = scripted(tmp_path)
    run = rig.analyse()
    result = rig.run_files(run.run_id)["result"]
    assert result["parameters"]["live_ai"] == {"non_synthetic_sources": 0, "switch_on": False}
    assert result["parameters"]["serialiser_version"] == "serialise-2"
    assert [c["call_id"] for c in result["calls"]] == [
        "X-S1-001-004",
        "X-S2-001-001",
        "X-S3-001-001",
    ]
    assert result["links"]["map_version"] == "0.1"
    assert json.dumps(result)  # plain values only


def test_D1_the_service_acknowledges_the_unread_pages_and_lists_the_not_read_ones(
    tmp_path: Path,
) -> None:
    rig = scripted(tmp_path)
    assert rig.analysis.unread_pages(rig.id) == {}
    assert rig.analysis.acknowledge_unread(rig.id) == {}
    ack = rig.store.read_state(rig.id).unread_acknowledged
    assert ack is not None and ack.by == "local" and ack.pages == {}
    none = rig.analysis.not_read_pages(rig.id)
    assert none.unreadable == {} and none.failed == {}
    assert stages_reply([], []) != ""  # the reply builders stay importable for the next slice


def test_S_F6_a_write_that_fails_while_the_map_is_stored_leaves_it_not_complete_and_retry_redoes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gateway = ScriptedGateway()
    rig = scripted(tmp_path, gateway=gateway)
    real = rig.repository.replace_units

    def failing(initiative_id: str, kind: str, units: Sequence[Unit]) -> None:
        if kind == "process_flow":
            raise WriteFailed("units/process_flow.json", "the disk is full", retryable=True)
        real(initiative_id, kind, units)

    with monkeypatch.context() as patch:
        patch.setattr(rig.repository, "replace_units", failing)
        run = rig.analyse()
    assert run.status == "failed" and run.error is not None
    assert run.error.kind == "storage" and run.error.retryable
    # The stage is not marked complete, so a Retry redoes it (and asks stages and steps again).
    assert "assembled" not in rig.store.read_state(rig.id).completed
    gateway.script("p03.propose_stages_and_lanes", STAGES)
    gateway.script("p03.extract_steps", steps_reply(good_steps()))
    again = rig.analyse()
    assert again.status == "completed", again.error
    assert len(rig.units("process_flow")) == 3
    assert [u.id for u in rig.units()][:1] == ["EU-S1-001-01"]
