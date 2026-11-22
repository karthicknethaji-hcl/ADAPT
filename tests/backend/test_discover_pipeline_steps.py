"""Stories: D2 (analysis: DIS-08, DIS-09, DIS-40, DIS-41), A2 (a quote that is not on the page is
rejected: AIS-08), A4 (failure is visible: AIS-13), D3 (steps, flows and flags: DIS-10 to
DIS-13) and S-F7 (a run that cannot go on says what failed: FND-13). Stage 2b and 2c, the stages
and lanes and the steps. Every page and every reply is synthetic."""

from pathlib import Path
from typing import Any

import pytest

from ai.gateway import GatewayError
from discover import prompt_inputs
from discover.work import Work
from repository.models import Unit
from tests.backend.discover_support import (
    MIXED_PDF,
    Q_MANAGER,
    S1_PDF,
    S2_PDF,
    S3_PDF,
    DiscoverRig,
    ScriptedGateway,
    block,
    lane_item,
    p02_reply,
    p03_reply,
    stage_item,
    stages_reply,
    step_item,
    steps_reply,
    unit,
)
from tests.backend.test_discover_pipeline_units import (
    Q_SEGREGATION,
    S2_REPLY,
    S3_REPLY,
)

N_REQUEST = "1. Request. The borrower submits an equipment loan request to the store keeper."
N_APPROVAL = "2. Approval. The department head approves the request."
N_ISSUE = "3. Issue. The store keeper checks the item, records its condition on form LF-1"
N_RETURN = (
    "4. Return. The borrower returns the item to the store keeper within 7 days of the end date."
)

U_REQUEST, U_APPROVAL = "EU-S1-001-01", "EU-S1-001-02"
U_FIRST = "EU-S1-001-01"
U_ISSUE, U_SEGREGATION, U_RETURN = "EU-S1-002-01", "EU-S1-002-02", "EU-S1-003-01"

S1_UNITS = p03_reply(
    [
        unit("u-1", "S1", 1, N_REQUEST, subject="borrower"),
        unit("u-2", "S1", 1, N_APPROVAL, subject="department head"),
        unit("u-3", "S1", 2, N_ISSUE, subject="store keeper"),
        unit("u-4", "S1", 2, Q_SEGREGATION, kind="restriction"),
        unit("u-5", "S1", 3, N_RETURN),
    ],
    no_content=[("S1", 4, "A title with no statements")],
)

STAGES = stages_reply(
    [
        stage_item(
            "s-1",
            "Request and approval",
            [U_REQUEST, U_APPROVAL],
            origin="HCLTech label",
            basis="Inferred",
        ),
        stage_item(
            "s-2", "Issue and return", [U_ISSUE, U_RETURN], origin="HCLTech label", basis="Inferred"
        ),
        stage_item("s-3", "Approval", [U_APPROVAL]),
    ],
    [
        lane_item("l-1", "borrower", [U_REQUEST]),
        lane_item("l-2", "department head", [U_APPROVAL]),
        lane_item("l-3", "store keeper", [U_REQUEST]),
    ],
)


def good_steps() -> list[dict[str, Any]]:
    return [
        step_item(
            "t-1",
            "submits an equipment loan request",
            [U_REQUEST],
            lane="borrower",
            stage="Request and approval",
        ),
        step_item(
            "t-2",
            "approves the request",
            [U_APPROVAL],
            lane="department head",
            stage="Request and approval",
            order_from=[("t-1", U_APPROVAL)],
        ),
        step_item(
            "t-3",
            "checks the item",
            [U_ISSUE],
            lane="store keeper",
            stage="Issue and return",
            order_from=[("t-2", U_ISSUE)],
            is_control=True,
            control_unit=U_ISSUE,
        ),
        step_item(
            "t-4",
            "returns the item to the store keeper",
            [U_RETURN],
            lane="borrower",
            stage="Issue and return",
            order_from=[("t-3", U_RETURN)],
        ),
    ]


def build(
    tmp_path: Path,
    steps: list[dict[str, Any]] | None = None,
    *,
    stages: str = STAGES,
    gateway: ScriptedGateway | None = None,
) -> tuple[DiscoverRig, Any, Work]:
    gateway = gateway or ScriptedGateway()
    gateway.script("p03.extract_evidence_units", S1_UNITS, S2_REPLY, S3_REPLY)
    gateway.script("p03.propose_stages_and_lanes", stages)
    gateway.script("p03.extract_steps", steps_reply(steps if steps is not None else good_steps()))
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(S1_PDF)
    rig.add(S2_PDF)
    rig.add(S3_PDF, role="Target")
    run, work = rig.go(2)
    return rig, run, work


def step_of(work: Work, step_id: str) -> Unit:
    return next(s for s in work.steps if s.id == step_id)


def extra(unit_: Unit) -> dict[str, Any]:
    return dict(unit_.model_extra or {})


def rejected_by(run: Any) -> set[tuple[str | None, str]]:
    return {(r.unit, r.verifier) for r in run.rejections}


def test_D2_the_stages_prompt_gets_only_as_is_units_and_the_sources_table_says_not_provided(
    tmp_path: Path,
) -> None:
    rig, run, _ = build(tmp_path)
    assert run.status == "completed", run.error
    (request,) = rig.gateway.calls("p03.propose_stages_and_lanes")
    assert "Return the item within 5 days" in request.user_text  # S2 is As-Is
    assert "manager approval" not in request.user_text  # S3 is Target
    assert '"issue":"Not provided"' in request.user_text
    assert '"precedence":"Not provided"' in request.user_text
    assert '"id":"S3"' not in request.user_text
    (steps_request,) = rig.gateway.calls("p03.extract_steps")
    assert "manager approval" not in steps_request.user_text
    assert "Request and approval" in steps_request.user_text  # the stages that passed


def test_D2_stages_lanes_and_steps_get_their_ids_from_code_in_the_order_returned(
    tmp_path: Path,
) -> None:
    _, run, work = build(tmp_path)
    assert [s.id for s in work.stage_records] == ["STG-01", "STG-02", "STG-03"]
    assert [lane.id for lane in work.lane_records] == ["LN-01", "LN-02", "LN-03"]
    assert [s.id for s in work.steps] == ["ST-01", "ST-02", "ST-03", "ST-04"]
    assert [s.temp_id for s in work.stage_records] == ["s-1", "s-2", "s-3"]
    assert [extra(s)["temp_id"] for s in work.steps] == ["t-1", "t-2", "t-3", "t-4"]
    assert all(s.verification == "verified" for s in work.stage_records + work.lane_records)
    assert [f.id for f in work.flows] == [
        "FL-ST-01-ST-02",
        "FL-ST-02-ST-03",
        "FL-ST-03-ST-04",
    ]
    assert run.counts.proposed == 7 + 6 + 4 + 3  # units, stages and lanes, steps, flows
    assert run.counts.rejected == 0


def test_D2_a_step_carries_six_fields_its_lane_stage_and_units_and_a_flow_follows_its_order_unit(
    tmp_path: Path,
) -> None:
    _, _, work = build(tmp_path)
    for stored in [*work.steps, *work.flows]:
        for name in ("source_id", "location", "basis", "confidence", "provenance", "verification"):
            assert getattr(stored, name) not in ("", None, "Not recorded"), (stored.id, name)
        assert stored.origin == "live" and stored.provenance == "Automated"
    step = step_of(work, "ST-02")
    assert step.label == "approves the request" and step.kind == "process_step"
    assert (step.source_id, step.location, step.excerpt) == ("S1", "p. 1", N_APPROVAL)
    assert extra(step)["lane"] == "department head" and extra(step)["lane_id"] == "LN-02"
    assert extra(step)["stage"] == "Request and approval" and extra(step)["stage_id"] == "STG-01"
    assert extra(step)["unit_ids"] == [U_APPROVAL]
    assert step.created_by == "prompt:p03.extract_steps@v2"
    flow = next(f for f in work.flows if f.id == "FL-ST-01-ST-02")
    assert flow.kind == "process_flow" and flow.basis == "Stated" and flow.confidence == "High"
    assert (flow.source_id, flow.location, flow.excerpt) == ("S1", "p. 1", N_APPROVAL)
    assert extra(flow)["confidence_source"] == "rule" and extra(flow)["from_id"] == "ST-01"
    assert extra(flow)["order_unit_id"] == U_APPROVAL and flow.verification == "verified"


def test_D3_a_flow_whose_order_unit_states_no_order_is_medium_and_a_control_is_flagged_if_unsound(
    tmp_path: Path,
) -> None:
    steps = good_steps()
    steps[1] = step_item(
        "t-2",
        "approves the request",
        [U_APPROVAL],
        lane="department head",
        stage="Request and approval",
        order_from=[("t-1", U_SEGREGATION)],
    )
    steps[2] = step_item(
        "t-3",
        "checks the item",
        [U_ISSUE],
        lane="store keeper",
        stage="Issue and return",
        order_from=[("t-2", U_ISSUE)],
        is_control=True,
        control_unit=U_SEGREGATION,
    )
    _, run, work = build(tmp_path, steps)
    assert run.status == "completed", run.error
    flows = {f.id: f for f in work.flows}
    assert flows["FL-ST-01-ST-02"].confidence == "Medium"  # no sequence word in that unit
    assert flows["FL-ST-02-ST-03"].confidence == "High"
    assert all(extra(f)["confidence_source"] == "rule" for f in flows.values())
    # A control unit that is not one of the step's own units is flagged for review, not rejected.
    flagged = [f for f in step_of(work, "ST-03").flags if isinstance(f, dict)]
    assert {f["kind"] for f in flagged} == {"needs_review"}
    assert step_of(work, "ST-03").verification == "verified"
    assert {r.verifier for r in run.reviews} >= {
        "order_source_present",
        "control_unit_cites_control_word",
    }


def test_A2_a_step_whose_label_is_not_exact_words_from_its_unit_is_rejected_and_listed(
    tmp_path: Path,
) -> None:
    steps = good_steps()
    steps[0] = step_item(
        "t-1", "asks for equipment", [U_REQUEST], lane="borrower", stage="Request and approval"
    )
    _, run, work = build(tmp_path, steps)
    assert step_of(work, "ST-01").verification == "rejected"
    assert ("ST-01", "label_is_substring_of_cited_unit") in rejected_by(run)
    assert all("asks for equipment" not in r.reason for r in run.rejections)
    assert run.counts.rejected == 1 and run.status == "completed"


def test_D2_a_lane_that_is_not_in_the_list_and_a_stage_that_is_not_in_the_list_reject_the_step(
    tmp_path: Path,
) -> None:
    steps = good_steps()
    steps[0] = step_item(
        "t-1",
        "submits an equipment loan request",
        [U_REQUEST],
        lane="auditor",
        stage="Request and approval",
    )
    steps[1] = step_item(
        "t-2",
        "approves the request",
        [U_APPROVAL],
        lane="department head",
        stage="Closing",
        order_from=[("t-1", U_APPROVAL)],
    )
    steps[3] = step_item(
        "t-4", "returns the item to the store keeper", [U_RETURN], lane="Not stated in source"
    )
    _, run, work = build(tmp_path, steps)
    assert ("ST-01", "lane_in_list") in rejected_by(run)
    assert ("ST-02", "stage_in_list") in rejected_by(run)
    # "Not stated in source" is allowed and stored with no lane id; no stage is allowed too.
    last = step_of(work, "ST-04")
    assert last.verification == "verified"
    assert extra(last)["lane"] == "Not stated in source" and extra(last)["lane_id"] is None
    assert extra(last)["stage"] is None and extra(last)["stage_id"] is None


def test_D2_an_order_edge_naming_an_unknown_step_is_rejected_as_a_flow_only(
    tmp_path: Path,
) -> None:
    steps = good_steps()
    steps[1] = step_item(
        "t-2",
        "approves the request",
        [U_APPROVAL],
        lane="department head",
        stage="Request and approval",
        order_from=[("t-9", U_APPROVAL), ("t-1", U_APPROVAL)],
    )
    _, run, work = build(tmp_path, steps)
    assert run.status == "completed", run.error
    assert step_of(work, "ST-02").verification == "verified"  # the step is judged on its own
    assert "FL-ST-01-ST-02" in {f.id for f in work.flows}
    assert ("ST-02<-t-9", "id_resolves") in rejected_by(run)
    assert [r.unit for r in run.rejections] == ["ST-02<-t-9"]


def test_D2_an_order_that_cites_a_unit_that_was_not_supplied_is_rejected_as_a_flow_only(
    tmp_path: Path,
) -> None:
    steps = good_steps()
    steps[1] = step_item(
        "t-2",
        "approves the request",
        [U_APPROVAL],
        lane="department head",
        stage="Request and approval",
        order_from=[("t-1", "EU-S1-009-01")],
    )
    _, run, work = build(tmp_path, steps)
    assert step_of(work, "ST-02").verification == "verified"
    assert "FL-ST-01-ST-02" not in {f.id for f in work.flows}
    assert ("FL-ST-01-ST-02", "id_resolves") in rejected_by(run)


def test_D2_an_inferred_order_is_stored_as_an_inferred_medium_flow_and_the_step_is_not_flagged(
    tmp_path: Path,
) -> None:
    steps = good_steps()
    steps[1] = step_item(
        "t-2",
        "approves the request",
        [U_APPROVAL],
        lane="department head",
        stage="Request and approval",
        order_from=[("t-1", U_APPROVAL, "Inferred")],
    )
    _, run, work = build(tmp_path, steps)
    assert run.status == "completed", run.error
    flow = next(f for f in work.flows if f.id == "FL-ST-01-ST-02")
    assert (
        flow.basis == "Inferred" and flow.confidence == "Medium" and flow.verification == "verified"
    )
    assert extra(flow)["order_unit_id"] == U_APPROVAL and extra(flow)["flow_kind"] == "stated"
    # No sequence word is looked for in an order that says it is read from reading order.
    assert step_of(work, "ST-02").verification == "verified"
    assert "order_source_present" not in {
        f["verifier"] for f in step_of(work, "ST-02").flags if isinstance(f, dict)
    }
    assert "order_source_present" not in {r.verifier for r in run.reviews}
    # A stated order from the same reply is unchanged.
    assert next(f for f in work.flows if f.id == "FL-ST-02-ST-03").basis == "Stated"


def test_D2_an_inferred_order_that_cites_a_unit_of_another_step_is_rejected_as_a_flow_only(
    tmp_path: Path,
) -> None:
    steps = good_steps()
    steps[1] = step_item(
        "t-2",
        "approves the request",
        [U_APPROVAL],
        lane="department head",
        stage="Request and approval",
        order_from=[("t-1", U_REQUEST, "Inferred")],  # a unit of t-1, not of t-2
    )
    _, run, work = build(tmp_path, steps)
    assert step_of(work, "ST-02").verification == "verified"
    assert "FL-ST-01-ST-02" not in {f.id for f in work.flows}
    assert ("FL-ST-01-ST-02", "order_source_present") in rejected_by(run)


def test_D2_steps_that_follow_each_other_in_a_loop_are_rejected_and_listed(tmp_path: Path) -> None:
    steps = good_steps()
    steps[0] = step_item(
        "t-1",
        "submits an equipment loan request",
        [U_REQUEST],
        lane="borrower",
        stage="Request and approval",
        order_from=[("t-2", U_REQUEST)],
    )
    _, run, work = build(tmp_path, steps)
    assert ("ST-01", "order_has_no_cycle") in rejected_by(run)
    assert step_of(work, "ST-01").verification == "rejected"


def test_D2_a_floated_step_with_an_order_is_rejected(tmp_path: Path) -> None:
    steps = good_steps()
    steps[3] = step_item(
        "t-4",
        "returns the item to the store keeper",
        [U_RETURN],
        lane="borrower",
        position="floated",
        dispute_note="Two units disagree",
        order_from=[("t-3", U_RETURN)],
    )
    _, run, _ = build(tmp_path, steps)
    assert ("ST-04", "floated_has_no_order") in rejected_by(run)


def test_D2_a_stages_reply_cut_off_at_its_limit_is_asked_again_with_twice_the_room(
    tmp_path: Path,
) -> None:
    def cut_off(_: object) -> str:
        raise GatewayError(
            "truncated", "The reply was cut off at max_tokens (16000). It is not complete."
        )

    gateway = ScriptedGateway().script("p03.propose_stages_and_lanes", cut_off)
    _, run, work = build(tmp_path, gateway=gateway)
    assert run.status == "completed", run.error
    limits = [r.max_tokens for r in gateway.calls("p03.propose_stages_and_lanes")]
    assert limits == [16000, 32000]
    assert work.failed_asks == []  # too long is not a failed ask
    assert any("cut off at 16000 tokens" in w and "room for 32000" in w for w in run.warnings)


def test_D2_a_lane_not_named_in_its_units_is_asked_again_and_a_good_second_reply_is_used(
    tmp_path: Path,
) -> None:
    bad = stages_reply(
        [
            stage_item(
                "s-1", "Request and approval", [U_REQUEST], origin="HCLTech label", basis="Inferred"
            )
        ],
        [lane_item("l-1", "borrower", [U_REQUEST]), lane_item("l-2", "warehouse clerk", [U_ISSUE])],
    )
    good = stages_reply(
        [
            stage_item(
                "s-1", "Request and approval", [U_REQUEST], origin="HCLTech label", basis="Inferred"
            )
        ],
        [lane_item("l-1", "borrower", [U_REQUEST]), lane_item("l-2", "store keeper", [U_ISSUE])],
    )
    steps = [
        step_item(
            "t-1",
            "submits an equipment loan request",
            [U_REQUEST],
            lane="borrower",
            stage="Request and approval",
        )
    ]
    gateway = ScriptedGateway().script("p03.propose_stages_and_lanes", bad)
    _, run, work = build(tmp_path, steps, stages=good, gateway=gateway)
    assert run.status == "completed", run.error
    assert len(gateway.calls("p03.propose_stages_and_lanes")) == 2
    assert [f["rule"] for f in work.failed_asks] == ["lane_name_is_substring_of_a_cited_unit"]
    assert [lane.name for lane in work.lane_records] == ["borrower", "store keeper"]
    assert {lane.verification for lane in work.lane_records} == {"verified"}


def test_D2_a_stage_or_lane_that_is_not_in_its_cited_units_is_rejected_and_never_offered(
    tmp_path: Path,
) -> None:
    stages = stages_reply(
        [
            stage_item(
                "s-1", "Request and approval", [U_REQUEST], origin="HCLTech label", basis="Inferred"
            ),
            stage_item("s-2", "Handover to the warehouse", [U_ISSUE]),
            stage_item("s-3", "Return", [U_RETURN], origin="HCLTech label", basis="Stated"),
        ],
        [lane_item("l-1", "borrower", [U_REQUEST]), lane_item("l-2", "warehouse clerk", [U_ISSUE])],
    )
    steps = [
        step_item(
            "t-1",
            "submits an equipment loan request",
            [U_REQUEST],
            lane="borrower",
            stage="Request and approval",
        )
    ]
    # The lane that is not named in its units is asked about again, twice; the last ask is kept as
    # it is (never repaired) and the lane is rejected on its own.
    gateway = ScriptedGateway().script("p03.propose_stages_and_lanes", stages, stages)
    _, run, work = build(tmp_path, steps, stages=stages, gateway=gateway)
    assert len(gateway.calls("p03.propose_stages_and_lanes")) == 3
    assert [f["rule"] for f in work.failed_asks] == ["lane_name_is_substring_of_a_cited_unit"] * 2
    assert [s.verification for s in work.stage_records] == ["verified", "rejected", "rejected"]
    assert [lane.verification for lane in work.lane_records] == ["verified", "rejected"]
    assert ("STG-02", "stage_source_wording_is_substring_of_a_cited_unit") in rejected_by(run)
    assert ("STG-03", "stated_matches_source_wording") in rejected_by(run)
    assert ("LN-02", "lane_name_is_substring_of_a_cited_unit") in rejected_by(run)
    assert work.stage_records[1].reasons and work.lane_records[1].reasons
    # A rejected stage and a rejected lane are never offered to the steps.
    names = {s.name for s in work.stage_records if s.verification == "verified"}
    assert names == {"Request and approval"}
    # A step in a lane that was rejected is itself rejected by the lane list.
    steps = [step_item("t-1", "checks the item", [U_ISSUE], lane="warehouse clerk")]
    again = ScriptedGateway().script("p03.propose_stages_and_lanes", stages, stages)
    _, run2, _ = build(tmp_path / "again", steps, stages=stages, gateway=again)
    assert ("ST-01", "lane_in_list") in rejected_by(run2)


def test_A4_a_stages_reply_that_fails_its_own_checks_three_times_fails_the_run_naming_the_rule(
    tmp_path: Path,
) -> None:
    twice = stages_reply(
        [
            stage_item("s-1", "A", [U_REQUEST], origin="HCLTech label", basis="Inferred"),
            stage_item("s-1", "B", [U_APPROVAL], origin="HCLTech label", basis="Inferred"),
        ],
        [lane_item("l-1", "borrower", [U_REQUEST])],
    )
    gateway = ScriptedGateway(strict=False)
    _, run, work = build(tmp_path, stages=twice, gateway=gateway)
    assert run.status == "failed" and run.error is not None
    assert run.error.kind == "reply_rejected" and run.error.retryable is True
    assert "temp_ids_unique" in run.error.message and "3 asks" in run.error.message
    assert "not repaired" in run.error.message and "Retry" in run.error.message
    assert len(gateway.calls("p03.propose_stages_and_lanes")) == 3
    assert [f["rule"] for f in work.failed_asks] == ["temp_ids_unique"] * 3
    assert gateway.calls("p03.extract_steps") == []
    # Verified units from the first stage were kept, and the run says so.
    assert run.error.kept.startswith("7 verified")


def test_A4_a_steps_reply_that_fails_on_two_asks_and_fits_on_the_third_succeeds(
    tmp_path: Path,
) -> None:
    gateway = ScriptedGateway()
    gateway.script("p03.extract_steps", "not json", "{}")
    _, run, work = build(tmp_path, gateway=gateway)
    assert run.status == "completed", run.error
    assert [f["rule"] for f in work.failed_asks] == ["schema_valid", "schema_valid"]
    assert len(gateway.calls("p03.extract_steps")) == 3
    assert [s.id for s in work.steps] == ["ST-01", "ST-02", "ST-03", "ST-04"]


def test_S_F7_a_set_of_units_too_large_for_one_call_fails_the_run_with_a_named_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(prompt_inputs, "ALL_UNITS_MAX_INPUT_CHARS", 300)
    gateway = ScriptedGateway()
    rig, run, _ = build(tmp_path, gateway=gateway)
    assert run.status == "failed" and run.error is not None
    assert run.error.kind == "input_too_large" and "not split" in run.error.message
    assert gateway.calls("p03.propose_stages_and_lanes") == []  # nothing was sent for it
    assert run.error.kept.startswith("7 verified")
    assert len(rig.units()) == 7


def test_S_F7_with_no_as_is_unit_the_run_stops_and_says_so(tmp_path: Path) -> None:
    only = p03_reply([unit("u-1", "S1", 1, Q_MANAGER, kind="obligation")])
    gateway = ScriptedGateway().script("p03.extract_evidence_units", only)
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(S3_PDF)
    rig.ingest.set_role(rig.id, "S1", "Target")
    run, _ = rig.go(2)
    assert run.status == "failed" and run.error is not None and run.error.kind == "no_units"
    assert not run.error.retryable
    assert gateway.calls("p03.propose_stages_and_lanes") == []


def test_D2_a_step_on_an_image_read_unit_alone_must_be_low_and_is_pending_a_check(
    tmp_path: Path,
) -> None:
    page_two = p02_reply(
        [block("heading", "Equipment loan flow"), block("diagram_box", "Request approval step")]
    )
    units = p03_reply(
        [
            unit("u-1", "S1", 1, "The borrower asks the store keeper for a tool."),
            unit("u-2", "S1", 2, "Request approval step", mode="vision"),
        ]
    )
    stages = stages_reply(
        [stage_item("s-1", "Loans", [U_FIRST], origin="HCLTech label", basis="Inferred")],
        [lane_item("l-1", "store keeper", [U_FIRST])],
    )
    gateway = (
        ScriptedGateway()
        .script("p02.transcribe_page", page_two)
        .script("p03.extract_evidence_units", units)
        .script("p03.propose_stages_and_lanes", stages)
        .script(
            "p03.extract_steps",
            steps_reply(
                [
                    step_item(
                        "t-1",
                        "Request approval step",
                        ["EU-S1-002-01"],
                        lane="store keeper",
                        confidence="High",
                    ),
                    step_item(
                        "t-2", "asks the store keeper for a tool", [U_FIRST], lane="store keeper"
                    ),
                    step_item(
                        "t-3",
                        "Request approval step",
                        ["EU-S1-002-01"],
                        lane="store keeper",
                        confidence="Low",
                    ),
                ]
            ),
        )
    )
    rig = DiscoverRig(tmp_path, gateway)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    run, work = rig.go(2)
    assert run.status == "completed", run.error
    assert ("ST-01", "low_if_only_unchecked_vision") in rejected_by(run)
    assert step_of(work, "ST-02").verification == "verified"  # a text unit
    assert step_of(work, "ST-03").verification == "vision_spot_check_pending"
    assert step_of(work, "ST-03").confidence == "Low"
