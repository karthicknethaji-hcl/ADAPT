"""Verifiers for p12.refine_process proposals. Stories: A2 (invalid or fabricated output is
rejected), D3 (steps and flows), V2 (an added step must be cited). Synthetic data throughout."""

from ai.verifiers import targets_within_scope
from ai.verifiers.discover_refine import (
    NewStep,
    RefineOp,
    evidence_unit_exists_if_present,
    flow_runs_left_to_right,
    label_unchanged,
    op_fields_consistent,
    refine_add_step_is_cited,
    refine_targets,
    step_parent_of,
)

# --- op_fields_consistent ---------------------------------------------------------------------

GOOD_OPS = [
    RefineOp("reassign_lane", step_id="ST-01", to_lane="store keeper", reason="a unit says so"),
    RefineOp("reassign_stage", step_id="ST-01", to_stage="Issue"),
    RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-02"),
    RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-02", evidence_unit_id="EU-1"),
    RefineOp("remove_flow", from_step_id="ST-01", to_step_id="ST-02"),
    RefineOp("add_step", new_step=NewStep("lend the key", "store keeper"), reason="why"),
    RefineOp("reject_step", step_id="ST-03", reason="no unit supports it"),
    RefineOp("add_comment", step_id="ST-03", comment="ask the owner"),
]


def test_A2_every_op_with_exactly_its_own_fields_is_consistent() -> None:
    assert op_fields_consistent(GOOD_OPS) == []


def test_A2_planted_faults_each_op_missing_a_required_field_is_rejected() -> None:
    faults = {
        "reassign_lane no lane": RefineOp("reassign_lane", step_id="ST-01"),
        "reassign_lane no step": RefineOp("reassign_lane", to_lane="x"),
        "reassign_stage no stage": RefineOp("reassign_stage", step_id="ST-01"),
        "add_flow one end": RefineOp("add_flow", from_step_id="ST-01"),
        "remove_flow one end": RefineOp("remove_flow", to_step_id="ST-01"),
        "add_step no new_step": RefineOp("add_step", reason="why"),
        "add_step no reason": RefineOp("add_step", new_step=NewStep("lend the key", "x")),
        "add_step blank reason": RefineOp(
            "add_step", new_step=NewStep("lend the key", "x"), reason=" "
        ),
        "add_step blank label": RefineOp("add_step", new_step=NewStep(" ", "x"), reason="why"),
        "reject_step no reason": RefineOp("reject_step", step_id="ST-01"),
        "add_comment no comment": RefineOp("add_comment", step_id="ST-01"),
        "add_comment blank comment": RefineOp("add_comment", step_id="ST-01", comment=" "),
    }
    for fault, op in faults.items():
        found = op_fields_consistent([op])
        assert found, fault
        assert {(f.verifier, f.action, f.unit_ref) for f in found} == {
            ("op_fields_consistent", "reject", "proposal 1")
        }, fault


def test_A2_planted_faults_a_field_the_op_does_not_use_must_be_null() -> None:
    faults = {
        "reassign_lane with a stage": RefineOp(
            "reassign_lane", step_id="ST-01", to_lane="x", to_stage="Issue"
        ),
        "reassign_stage with a lane": RefineOp(
            "reassign_stage", step_id="ST-01", to_stage="Issue", to_lane="x"
        ),
        "add_flow with a step_id": RefineOp(
            "add_flow", step_id="ST-01", from_step_id="ST-01", to_step_id="ST-02"
        ),
        "remove_flow with a unit": RefineOp(
            "remove_flow", from_step_id="ST-01", to_step_id="ST-02", evidence_unit_id="EU-1"
        ),
        "add_step with a step_id": RefineOp(
            "add_step", step_id="ST-01", new_step=NewStep("lend the key", "x"), reason="why"
        ),
        "reject_step with a comment": RefineOp(
            "reject_step", step_id="ST-01", reason="why", comment="x"
        ),
        "add_comment with a lane": RefineOp(
            "add_comment", step_id="ST-01", comment="x", to_lane="x"
        ),
        "add_comment with a new_step": RefineOp(
            "add_comment", step_id="ST-01", comment="x", new_step=NewStep("lend the key", "x")
        ),
    }
    for fault, op in faults.items():
        assert op_fields_consistent([op]), fault


def test_A2_an_unknown_op_a_flow_to_itself_and_a_blank_unit_id_are_rejected() -> None:
    found = op_fields_consistent(
        [
            RefineOp("rename_step", step_id="ST-01"),
            RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-01"),
            RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-02", evidence_unit_id=" "),
        ]
    )
    assert [f.unit_ref for f in found] == ["proposal 1", "proposal 2", "proposal 3"]


# --- label_unchanged --------------------------------------------------------------------------


def test_D3_a_map_whose_labels_are_the_same_before_and_after_passes() -> None:
    before = {"ST-01": "fills in the form", "ST-02": "issues the key"}
    assert label_unchanged(before, dict(before)) == []
    assert label_unchanged(before, {**before, "ST-03": "a step that was added"}) == []
    assert label_unchanged(before, {"ST-01": "fills in the form"}) == []


def test_A2_planted_fault_a_label_that_would_change_is_rejected() -> None:
    found = label_unchanged(
        {"ST-01": "fills in the form", "ST-02": "issues the key"},
        {"ST-01": "completes the form", "ST-02": "issues the key"},
    )
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("label_unchanged", "reject", "ST-01")
    ]


# --- evidence_unit_exists_if_present ----------------------------------------------------------

UNIT_SOURCE = {"EU-1": "S1", "EU-2": "S2", "EU-3": "S3"}
ROLES = {"S1": "As-Is", "S2": "As-Is", "S3": "Target"}


def test_D3_no_unit_an_existing_as_is_unit_pass() -> None:
    ops = [
        RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-02"),
        RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-02", evidence_unit_id="EU-1"),
    ]
    assert evidence_unit_exists_if_present(ops, UNIT_SOURCE, ROLES) == []


def test_A2_planted_faults_a_unit_that_does_not_exist_or_is_not_as_is_is_rejected() -> None:
    ops = [
        RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-02", evidence_unit_id="EU-404"),
        RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-02", evidence_unit_id="EU-3"),
    ]
    found = evidence_unit_exists_if_present(ops, UNIT_SOURCE, ROLES)
    assert [(f.verifier, f.unit_ref) for f in found] == [
        ("evidence_unit_exists_if_present", "proposal 1"),
        ("evidence_unit_exists_if_present", "proposal 2"),
    ]


# --- scope: both ends of a flow ---------------------------------------------------------------

STEPS = ["ST-01", "ST-02", "ST-03", "ST-04"]


def test_D3_the_targets_of_proposals_include_both_ends_of_a_flow_once_each() -> None:
    ops = [
        RefineOp("reassign_lane", step_id="ST-01", to_lane="x"),
        RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-02"),
        RefineOp("add_step", new_step=NewStep("lend the key", "x"), reason="why"),
    ]
    assert refine_targets(ops) == ["ST-01", "ST-02"]


def test_D3_a_flow_with_both_ends_in_scope_passes_the_existing_scope_check() -> None:
    ops = [RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-02")]
    found = targets_within_scope(refine_targets(ops), ["ST-01", "ST-02"], step_parent_of(STEPS))
    assert found == []


def test_A2_planted_fault_a_flow_with_one_end_outside_the_scope_is_rejected() -> None:
    ops = [RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-03")]
    found = targets_within_scope(refine_targets(ops), ["ST-01", "ST-02"], step_parent_of(STEPS))
    assert [(f.verifier, f.unit_ref) for f in found] == [("targets_within_scope", "ST-03")]


def test_A2_a_flow_to_a_step_that_is_not_on_the_map_is_rejected_and_an_empty_scope_is_all() -> None:
    ops = [RefineOp("remove_flow", from_step_id="ST-01", to_step_id="ST-99")]
    found = targets_within_scope(refine_targets(ops), [], step_parent_of(STEPS))
    assert [f.unit_ref for f in found] == ["ST-99"]


# --- flow_runs_left_to_right ------------------------------------------------------------------

ORDER = ["Request", "Approval", "Issue"]
STAGE_OF = {"ST-01": "Request", "ST-02": "Approval", "ST-03": "Issue", "ST-04": None}


def test_D3_flows_to_a_later_or_the_same_stage_and_to_a_step_with_no_stage_pass() -> None:
    ops = [
        RefineOp("add_flow", from_step_id="ST-01", to_step_id="ST-03"),
        RefineOp("add_flow", from_step_id="ST-02", to_step_id="ST-02"),
        RefineOp("add_flow", from_step_id="ST-03", to_step_id="ST-04"),
    ]
    assert flow_runs_left_to_right(ops, STAGE_OF, ORDER, []) == []


def test_A2_planted_fault_an_added_flow_to_an_earlier_stage_is_rejected() -> None:
    ops = [RefineOp("add_flow", from_step_id="ST-03", to_step_id="ST-01")]
    found = flow_runs_left_to_right(ops, STAGE_OF, ORDER, [])
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("flow_runs_left_to_right", "reject", "proposal 1")
    ]


def test_A2_planted_fault_moving_a_step_to_a_stage_that_breaks_an_existing_flow() -> None:
    flows = [("ST-01", "ST-02"), ("ST-02", "ST-03")]
    ops = [RefineOp("reassign_stage", step_id="ST-02", to_stage="Request")]
    assert flow_runs_left_to_right(ops, STAGE_OF, ORDER, flows) == []  # Request to Issue is fine
    ops = [RefineOp("reassign_stage", step_id="ST-02", to_stage="Issue")]
    assert flow_runs_left_to_right(ops, STAGE_OF, ORDER, flows) == []  # Issue then Issue is fine
    ops = [RefineOp("reassign_stage", step_id="ST-03", to_stage="Request")]
    found = flow_runs_left_to_right(ops, STAGE_OF, ORDER, flows)
    assert [(f.unit_ref, "1 flow" in f.reason) for f in found] == [("proposal 1", True)]
    ops = [RefineOp("reassign_stage", step_id="ST-01", to_stage="Issue")]
    assert len(flow_runs_left_to_right(ops, STAGE_OF, ORDER, flows)) == 1


def test_D3_a_flow_that_was_already_backward_and_stays_so_is_not_this_proposals_fault() -> None:
    flows = [("ST-03", "ST-01")]
    ops = [RefineOp("reassign_stage", step_id="ST-03", to_stage="Issue")]
    assert flow_runs_left_to_right(ops, STAGE_OF, ORDER, flows) == []


def test_D3_proposals_are_read_in_order_a_removed_flow_cannot_be_broken_afterwards() -> None:
    flows = [("ST-01", "ST-02")]
    ops = [
        RefineOp("remove_flow", from_step_id="ST-01", to_step_id="ST-02"),
        RefineOp("reassign_stage", step_id="ST-01", to_stage="Issue"),
    ]
    assert flow_runs_left_to_right(ops, STAGE_OF, ORDER, flows) == []
    reverse = [ops[1], ops[0]]
    assert [f.unit_ref for f in flow_runs_left_to_right(reverse, STAGE_OF, ORDER, flows)] == [
        "proposal 1"
    ]


def test_D3_a_stage_that_is_not_in_the_stage_order_is_not_compared() -> None:
    ops = [RefineOp("add_flow", from_step_id="ST-03", to_step_id="ST-01")]
    assert flow_runs_left_to_right(ops, STAGE_OF, ["Request"], []) == []


# --- refine_add_step_is_cited (V2) ------------------------------------------------------------

TEXTS = {
    "EU-1": "The store keeper notifies finance for large loans",
    "EU-2": "The store keeper does not lend the key unless the form is signed",
}


def add_step(label: str, unit: str | None) -> RefineOp:
    return RefineOp("add_step", evidence_unit_id=unit, new_step=NewStep(label, "x"), reason="why")


def test_V2_an_added_step_citing_an_existing_unit_with_a_label_from_it_passes() -> None:
    ops = [add_step("notifies finance for large loans", "EU-1")]
    assert refine_add_step_is_cited(ops, UNIT_SOURCE, ROLES, TEXTS) == []


def test_V2_planted_fault_an_added_step_that_cites_no_unit_is_rejected_not_repaired() -> None:
    found = refine_add_step_is_cited(
        [add_step("notifies finance", None)], UNIT_SOURCE, ROLES, TEXTS
    )
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("refine_add_step_is_cited", "reject", "proposal 1")
    ]


def test_V2_planted_fault_a_label_that_is_not_exact_words_from_the_cited_unit() -> None:
    found = refine_add_step_is_cited(
        [add_step("tells the finance team", "EU-1")], UNIT_SOURCE, ROLES, TEXTS
    )
    assert [f.action for f in found] == ["reject"]
    assert "label" in found[0].reason


def test_V2_planted_fault_a_unit_that_does_not_exist_or_is_not_as_is_is_rejected() -> None:
    ops = [add_step("notifies finance", "EU-404"), add_step("notifies finance", "EU-3")]
    found = refine_add_step_is_cited(ops, UNIT_SOURCE, ROLES, {**TEXTS, "EU-3": "notifies finance"})
    assert [f.unit_ref for f in found] == ["proposal 1", "proposal 2"]
    assert {f.action for f in found} == {"reject"}


def test_V2_a_label_that_drops_a_negation_is_passed_on_as_review_and_other_ops_are_ignored() -> (
    None
):
    ops = [
        add_step("lend the key", "EU-2"),
        RefineOp("reject_step", step_id="ST-01", reason="why"),
    ]
    found = refine_add_step_is_cited(ops, UNIT_SOURCE, ROLES, TEXTS)
    assert {(f.unit_ref, f.action) for f in found} == {("proposal 1", "review")}
    assert any("a negation" in f.reason for f in found)


def test_V2_the_unit_text_must_be_available_to_check_against() -> None:
    found = refine_add_step_is_cited([add_step("notifies finance", "EU-1")], UNIT_SOURCE, ROLES, {})
    assert [f.action for f in found] == ["reject"]


def test_V2_an_op_can_be_read_from_its_json_object() -> None:
    op = RefineOp.from_mapping(
        {
            "op": "add_step",
            "step_id": None,
            "to_lane": None,
            "to_stage": None,
            "from_step_id": None,
            "to_step_id": None,
            "evidence_unit_id": "EU-1",
            "new_step": {"label": "notifies finance", "lane": "store keeper", "stage": None},
            "comment": None,
            "reason": "why",
        }
    )
    assert op == RefineOp(
        "add_step",
        evidence_unit_id="EU-1",
        new_step=NewStep("notifies finance", "store keeper", None),
        reason="why",
    )
