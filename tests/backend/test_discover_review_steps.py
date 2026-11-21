"""Stories: D2 and D3 (M5 review, finding 7): a step that cites no evidence unit that exists is
stored as a REJECTED step with its reason (like a rejected unit), never silently dropped, and the
counts of what was kept follow: a flow that touches a rejected step is not counted. Everything is
synthetic; no test here reaches the network."""

from pathlib import Path

from tests.backend.discover_support import step_item, steps_reply
from tests.backend.test_discover_pipeline_full import extra, scripted
from tests.backend.test_discover_pipeline_steps import U_APPROVAL, U_RETURN, good_steps


def steps_with_an_unresolvable_one() -> str:
    steps = good_steps()
    steps.append(
        step_item(
            "t-5",
            "files the report",
            ["EU-S1-009-01"],  # no such unit
            lane="borrower",
            stage="Issue and return",
            order_from=[("t-3", U_RETURN)],
        )
    )
    # t-4 now also follows the unresolvable step, so two flows touch it.
    steps[3] = step_item(
        "t-4",
        "returns the item to the store keeper",
        [U_RETURN],
        lane="borrower",
        stage="Issue and return",
        order_from=[("t-3", U_RETURN), ("t-5", U_APPROVAL)],
    )
    return steps_reply(steps)


def test_D2_a_step_that_cites_no_unit_that_exists_is_stored_rejected_with_its_reason(
    tmp_path: Path,
) -> None:
    rig = scripted(tmp_path, steps=steps_with_an_unresolvable_one())
    run = rig.analyse()
    assert run.status == "completed", run.error
    steps = {s.id: s for s in rig.units("process_step")}
    assert list(steps) == ["ST-01", "ST-02", "ST-03", "ST-04", "ST-05"]
    lost = steps["ST-05"]
    assert lost.verification == "rejected" and lost.label == "files the report"
    assert (lost.source_id, lost.location) == ("Not stated in source", "Not stated in source")
    assert extra(lost)["unit_ids"] == []  # the id the model made up is not kept as a citation
    flags = [f for f in lost.flags if isinstance(f, dict)]
    assert flags and all(f["kind"] == "rejected" for f in flags)
    assert "id_resolves" in {f["verifier"] for f in flags}  # the rule that rejected it
    # It is listed on the run record, like any rejected step.
    rejected_units = {r.unit for r in run.rejections}
    assert "ST-05" in rejected_units


def test_D3_the_screen_lists_the_rejected_step_and_counts_follow(tmp_path: Path) -> None:
    rig = scripted(tmp_path, steps=steps_with_an_unresolvable_one())
    rig.analyse()
    flows = {f.id for f in rig.units("process_flow")}
    # The flows whose ends are stored steps are stored (the rejected step is one of them) ...
    assert {"FL-ST-03-ST-05", "FL-ST-05-ST-04"} <= flows
    result = rig.run_files(rig.store.read_state(rig.id).run_ids[-1])["result"]
    section = result["steps"]
    assert section["stored_steps"] == 5 and section["flows_dropped"] == []
    # ... but they are not counted as kept: only the three flows between verified steps are.
    kept = result["kept"]["assembled"]
    stages, lanes = rig.store.read_stages(rig.id), rig.store.read_lanes(rig.id)
    assert stages is not None and lanes is not None
    verified = sum(1 for x in stages.stages if x.verification == "verified") + sum(
        1 for x in lanes.lanes if x.verification == "verified"
    )
    assert kept == verified + 4 + 3  # four steps that are not rejected, three clean flows


def test_D3_the_state_and_the_details_show_the_rejected_step_and_count_it_nowhere(
    tmp_path: Path,
) -> None:
    from discover.service import DiscoverService

    rig = scripted(tmp_path, steps=steps_with_an_unresolvable_one())
    rig.analyse()
    service = DiscoverService(
        rig.repository, rig.runs, switch_on=False, allow_list_path=rig.allow_list
    )
    state = service.state(rig.id)
    assert state.findings is not None
    shown = {s.id: s for s in state.findings.steps}
    assert shown["ST-05"].rejected is True and shown["ST-05"].verification == "rejected"
    assert shown["ST-05"].needs_review is False  # a rejected step never asks for a review
    handover_steps = {h.from_step for h in state.findings.handovers} | {
        h.to_step for h in state.findings.handovers
    }
    assert "ST-05" not in handover_steps  # no handover ends at a rejected step
    details = service.step_details(rig.id, "ST-05")
    assert details.id == "ST-05" and details.label == "files the report"
