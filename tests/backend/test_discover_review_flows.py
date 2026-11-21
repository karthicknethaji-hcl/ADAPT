"""Stories: S-F5, D3 and DIS-14 (M5 review, finding 11): removing a flow a person added keeps it
as a removed flow with its history, and a later connection of the same two steps never reuses its
id; handovers and the counts leave a removed flow out. Everything is synthetic; no test here
reaches the network."""

from pathlib import Path

from tests.backend.discover_edit_support import active_pairs, analysed, flows
from tests.backend.test_discover_approve import ready, stored

FROM, TO = "ST-03", "ST-02"  # different lanes, so the flow is a handover; no flow joins them yet


def handovers(rig: object) -> int:
    findings = rig.service.state(rig.id).findings  # type: ignore[attr-defined]
    assert findings is not None
    return len(findings.handovers)


def test_DIS14_a_removed_person_added_flow_is_kept_and_its_id_is_never_reused(
    tmp_path: Path,
) -> None:
    rig = analysed(tmp_path)
    assert handovers(rig) == 2
    rig.service.connect_steps(rig.id, FROM, TO)
    assert handovers(rig) == 3
    first = [
        u
        for u in rig.repository.list_units(rig.id, "process_flow")
        if u.id.startswith("FL-ST-03-ST-02")
    ]
    assert [u.id for u in first] == ["FL-ST-03-ST-02"]
    rig.service.disconnect_steps(rig.id, FROM, TO, None)
    assert handovers(rig) == 2  # a removed flow is no handover
    assert (FROM, TO) not in active_pairs(rig)
    kept = rig.repository.get_unit(rig.id, "process_flow", "FL-ST-03-ST-02")
    assert (kept.model_extra or {})["removed"] is True and len(kept.history) == 1
    # Connecting the same two steps again makes a NEW flow with a NEW id.
    rig.service.connect_steps(rig.id, FROM, TO)
    ids = [u.id for u in rig.repository.list_units(rig.id, "process_flow")]
    assert "FL-ST-03-ST-02" in ids and "FL-ST-03-ST-02-M2" in ids
    assert len(ids) == len(set(ids))
    assert (FROM, TO) in active_pairs(rig) and handovers(rig) == 3
    # The first one still reads as removed; the second is the live one.
    by_id = {(f.from_id, f.to_id, f.removed) for f in flows(rig)}
    assert (FROM, TO, True) in by_id and (FROM, TO, False) in by_id
    # Removing the second keeps it as well, and a third connection takes the next free id.
    rig.service.disconnect_steps(rig.id, FROM, TO, "I added it by mistake")
    rig.service.connect_steps(rig.id, FROM, TO)
    ids = [u.id for u in rig.repository.list_units(rig.id, "process_flow")]
    assert {"FL-ST-03-ST-02", "FL-ST-03-ST-02-M2", "FL-ST-03-ST-02-M3"} <= set(ids)
    second = rig.repository.get_unit(rig.id, "process_flow", "FL-ST-03-ST-02-M2")
    assert second.history[-1].note == "I added it by mistake"  # a reason given is kept


def test_DIS37_the_counts_of_an_approved_baseline_leave_a_removed_added_flow_out(
    tmp_path: Path,
) -> None:
    rig = ready(tmp_path)
    rig.service.connect_steps(rig.id, FROM, TO)
    rig.service.disconnect_steps(rig.id, FROM, TO, None)
    rig.service.approve_baseline(rig.id)
    (record,) = stored(rig)["versions"]
    assert record["counts"]["flows"] == 3  # the three stated flows; the removed one is not counted
