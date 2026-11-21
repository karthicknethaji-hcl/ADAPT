"""Step verifiers for p03.extract_steps and p12.refine_process. Stories: A2 (fabricated or invalid
output is rejected), D3 (steps and flows). Synthetic data throughout."""

from ai.verifiers import OrderEdge
from ai.verifiers.discover_steps import (
    CONTROL_WORDS,
    StepDraft,
    control_unit_cites_control_word,
    cut_keeps_negation,
    floated_has_no_order,
    lane_in_list,
    low_if_only_unchecked_vision,
    order_has_no_cycle,
    stage_in_list,
)
from ai.verifiers.discover_units import UnitStatus

LANES = ["borrower", "store keeper"]
STAGES = ["Request", "Issue"]


def test_D3_a_lane_in_the_list_and_not_stated_in_source_pass() -> None:
    refs = [("t-1", "borrower"), ("t-2", "store  keeper"), ("t-3", "Not stated in source")]
    assert lane_in_list(refs, LANES) == []


def test_A2_planted_fault_a_lane_that_is_not_in_the_list_is_rejected() -> None:
    found = lane_in_list([("t-1", "finance partner"), ("t-2", "Borrower")], LANES)
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("lane_in_list", "reject", "t-1"),
        ("lane_in_list", "reject", "t-2"),
    ]


def test_D3_not_stated_in_source_can_be_refused_for_a_proposal_that_names_a_lane() -> None:
    found = lane_in_list([("proposal 1", "Not stated in source")], LANES, allow_not_stated=False)
    assert [f.unit_ref for f in found] == ["proposal 1"]


def test_D3_a_stage_in_the_list_and_null_pass_and_a_stage_outside_it_does_not() -> None:
    assert stage_in_list([("t-1", "Issue"), ("t-2", None)], STAGES) == []
    found = stage_in_list([("t-1", "Approval")], STAGES)
    assert [(f.verifier, f.unit_ref) for f in found] == [("stage_in_list", "t-1")]


def test_D3_null_can_be_refused_where_a_stage_is_required() -> None:
    found = stage_in_list([("proposal 2", None)], STAGES, allow_null=False)
    assert [f.unit_ref for f in found] == ["proposal 2"]


def test_D3_a_placed_step_and_a_floated_step_with_a_note_and_no_order_pass() -> None:
    steps = [
        StepDraft("t-1", "x", ("u",), "placed", ("t-2",)),
        StepDraft("t-2", "y", ("u",), "floated", (), "units disagree on the order"),
    ]
    assert floated_has_no_order(steps) == []


def test_A2_planted_fault_a_floated_step_that_also_gives_order_from_is_rejected() -> None:
    steps = [StepDraft("t-1", "x", ("u",), "floated", ("t-2",), "units disagree")]
    found = floated_has_no_order(steps)
    assert [(f.verifier, f.unit_ref) for f in found] == [("floated_has_no_order", "t-1")]
    assert "follows" in found[0].reason


def test_A2_a_floated_step_with_no_dispute_note_and_an_unknown_position_are_rejected() -> None:
    steps = [
        StepDraft("t-1", "x", ("u",), "floated", (), None),
        StepDraft("t-2", "y", ("u",), "floated", (), "  "),
        StepDraft("t-3", "z", ("u",), "hovering"),
    ]
    assert [f.unit_ref for f in floated_has_no_order(steps)] == ["t-1", "t-2", "t-3"]


QUOTE = "The storekeeper does not release the key unless the form is signed"


def test_D3_a_cut_that_keeps_every_negation_has_no_finding() -> None:
    assert cut_keeps_negation("does not release the key", [QUOTE]) == []
    assert cut_keeps_negation("The storekeeper does not release", [QUOTE]) == []


def test_A2_planted_fault_a_label_that_drops_not_is_flagged_for_review_under_the_prompt_name() -> (
    None
):
    found = cut_keeps_negation("release the key", [QUOTE], unit_ref="t-1")
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("cut_keeps_negation", "review", "t-1")
    ]


def test_A2_planted_fault_a_label_cut_in_the_middle_with_an_ellipsis_that_drops_not() -> None:
    found = cut_keeps_negation("The storekeeper … release the key", [QUOTE])
    assert [f.action for f in found] == ["review"]


def test_D3_a_dropped_condition_is_not_this_checks_business_and_a_missing_label_is_not_either() -> (
    None
):
    assert cut_keeps_negation("The storekeeper does not release the key", [QUOTE]) == []
    assert cut_keeps_negation("something that is not there", [QUOTE]) == []


def test_D3_a_control_step_citing_its_own_unit_with_a_control_word_passes() -> None:
    texts = {"EU-1": "The supervisor must approve the loan", "EU-2": "The key is handed over"}
    steps = [
        StepDraft("t-1", "x", ("EU-1", "EU-2"), "placed", is_control=True, control_unit_id="EU-1"),
        StepDraft("t-2", "y", ("EU-2",), "placed", is_control=False),
    ]
    assert control_unit_cites_control_word(steps, texts) == []


def test_A2_planted_faults_each_unsupported_control_point_is_flagged_for_review() -> None:
    texts = {"EU-1": "The key is handed over", "EU-2": "Please sign here", "EU-3": "A signal lamp"}
    steps = [
        StepDraft("t-1", "x", ("EU-1",), "placed", is_control=True, control_unit_id="EU-1"),
        StepDraft("t-2", "x", ("EU-1",), "placed", is_control=True, control_unit_id="EU-2"),
        StepDraft("t-3", "x", ("EU-1",), "placed", is_control=True, control_unit_id=None),
        StepDraft("t-4", "x", ("EU-9",), "placed", is_control=True, control_unit_id="EU-9"),
        StepDraft("t-5", "x", ("EU-3",), "placed", is_control=True, control_unit_id="EU-3"),
    ]
    found = control_unit_cites_control_word(steps, texts)
    assert [f.unit_ref for f in found] == ["t-1", "t-2", "t-3", "t-4", "t-5"]
    assert {f.action for f in found} == {"review"}
    assert {f.verifier for f in found} == {"control_unit_cites_control_word"}


def test_D3_a_step_that_is_not_a_control_needs_nothing_even_with_a_stray_control_unit() -> None:
    steps = [StepDraft("t-1", "x", ("EU-1",), "placed", is_control=False, control_unit_id="EU-9")]
    assert control_unit_cites_control_word(steps, {}) == []


def test_D3_the_control_word_list_is_named_and_holds_the_words_of_the_plan() -> None:
    for word in ("check", "test", "approve", "approval", "sign", "signature", "confirm"):
        assert word in CONTROL_WORDS
    for word in ("verify", "inspect", "authorise", "authorize"):
        assert word in CONTROL_WORDS


UNITS = {
    "EU-V1": UnitStatus("EU-V1", "vision", "vision_spot_check_pending"),
    "EU-V2": UnitStatus("EU-V2", "vision", "vision_spot_check_pending"),
    "EU-C": UnitStatus("EU-C", "vision", "verified_by_human"),
    "EU-T": UnitStatus("EU-T", "text", "verified"),
}


def test_D3_a_step_on_only_unchecked_image_units_with_low_confidence_passes() -> None:
    steps = [StepDraft("t-1", "x", ("EU-V1", "EU-V2"), "placed", confidence="Low")]
    assert low_if_only_unchecked_vision(steps, UNITS) == []


def test_A2_planted_fault_a_step_on_only_unchecked_image_units_with_high_confidence() -> None:
    steps = [StepDraft("t-1", "x", ("EU-V1",), "placed", confidence="High")]
    found = low_if_only_unchecked_vision(steps, UNITS)
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("low_if_only_unchecked_vision", "reject", "t-1")
    ]


def test_D3_one_checked_or_text_unit_among_the_cited_units_lifts_the_rule() -> None:
    steps = [
        StepDraft("t-1", "x", ("EU-V1", "EU-C"), "placed", confidence="High"),
        StepDraft("t-2", "x", ("EU-V1", "EU-T"), "placed", confidence="Medium"),
    ]
    assert low_if_only_unchecked_vision(steps, UNITS) == []


def test_D3_a_step_with_no_known_unit_is_left_to_id_resolves() -> None:
    steps = [StepDraft("t-1", "x", ("EU-404",), "placed", confidence="High")]
    assert low_if_only_unchecked_vision(steps, UNITS) == []


def edge(step: str, follows: str) -> OrderEdge:
    return OrderEdge(step, follows, "EU-1")


def test_D3_a_chain_and_a_diamond_have_no_cycle() -> None:
    chain = [edge("t-2", "t-1"), edge("t-3", "t-2")]
    diamond = [edge("t-2", "t-1"), edge("t-3", "t-1"), edge("t-4", "t-2"), edge("t-4", "t-3")]
    assert order_has_no_cycle(chain) == []
    assert order_has_no_cycle(diamond) == []
    assert order_has_no_cycle([]) == []


def test_D3_planted_fault_a_loop_of_three_steps_is_one_finding_naming_its_first_step() -> None:
    found = order_has_no_cycle([edge("t-2", "t-1"), edge("t-3", "t-2"), edge("t-1", "t-3")])
    assert [(f.verifier, f.action, f.unit_ref) for f in found] == [
        ("order_has_no_cycle", "reject", "t-1")
    ]
    assert "3 steps" in found[0].reason


def test_D3_two_loops_and_a_self_loop_are_each_found_and_a_tail_is_not() -> None:
    edges = [
        edge("t-2", "t-1"),
        edge("t-1", "t-2"),
        edge("t-5", "t-4"),
        edge("t-4", "t-5"),
        edge("t-7", "t-7"),
        edge("t-9", "t-1"),
    ]
    found = order_has_no_cycle(edges)
    assert sorted(f.unit_ref or "" for f in found) == ["t-1", "t-4", "t-7"]


def test_D3_a_long_chain_with_a_loop_at_the_end_does_not_exhaust_the_stack() -> None:
    edges = [edge(f"t-{n + 1}", f"t-{n}") for n in range(1, 5000)]
    assert order_has_no_cycle(edges) == []
    edges.append(edge("t-1", "t-5000"))
    found = order_has_no_cycle(edges)
    assert len(found) == 1 and "5000 steps" in found[0].reason
