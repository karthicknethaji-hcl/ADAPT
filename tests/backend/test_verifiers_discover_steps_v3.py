"""Stories: D3 (steps and flows: DIS-10 to DIS-13, DIS-41) and A2 (invalid output is rejected or
listed: AIS-08). The checks p03.extract_steps version 3 adds: an order drawn back to an earlier step
is a return and is not a loop, and no step or arrow unit is left out without a coded reason. Each
check has planted faults. Synthetic data throughout."""

from ai.verifiers import OrderEdge
from ai.verifiers.discover_steps import (
    UNPLACED_REASONS,
    order_has_no_cycle,
    steps_account_for_units,
)
from ai.verifiers.findings import REVIEW


def edge(step: str, follows: str) -> OrderEdge:
    return OrderEdge(step_id=step, follows_step_id=follows, order_unit_id="EU-1")


CHAIN = [edge("ST-02", "ST-01"), edge("ST-03", "ST-02"), edge("ST-04", "ST-03")]
BACK = edge("ST-01", "ST-03")  # the "No" exit of the question box ST-03 goes back to ST-01


# --- returns --------------------------------------------------------------------------------------


def test_D3_an_arrow_drawn_back_to_an_earlier_step_is_not_a_loop_when_it_is_a_return() -> None:
    assert order_has_no_cycle([*CHAIN, BACK], {("ST-01", "ST-03")}) == []


def test_A2_planted_fault_the_same_arrow_not_marked_as_a_return_is_still_a_loop() -> None:
    found = order_has_no_cycle([*CHAIN, BACK])
    assert [(f.verifier, f.action) for f in found] == [("order_has_no_cycle", "reject")]


def test_A2_planted_fault_a_loop_among_the_other_orders_is_found_with_a_return_marked() -> None:
    chain_loop = [*CHAIN, edge("ST-02", "ST-04")]  # ST-02 -> ST-03 -> ST-04 -> ST-02
    found = order_has_no_cycle([*chain_loop, BACK], {("ST-01", "ST-03")})
    assert [f.action for f in found] == ["reject"]


def test_A2_a_return_that_closes_no_loop_is_flagged_for_review_not_rejected() -> None:
    wrongly = edge("ST-04", "ST-01")  # said to go back, but ST-04 does not lead to ST-01
    found = order_has_no_cycle([*CHAIN, wrongly], {("ST-04", "ST-01")})
    assert [(f.unit_ref, f.action) for f in found] == [("ST-04", REVIEW)]


def test_D3_without_returns_the_check_is_what_it_was() -> None:
    assert order_has_no_cycle(CHAIN) == []
    assert order_has_no_cycle([]) == []


# --- nothing is left out silently --------------------------------------------------------------


REQUIRED = {"EU-1", "EU-2", "EU-3", "EU-4"}
SUPPLIED = REQUIRED | {"EU-9"}


def test_D3_every_required_unit_cited_or_listed_with_a_coded_reason_passes() -> None:
    found = steps_account_for_units(
        REQUIRED,
        cited={"EU-1", "EU-2", "EU-3"},
        unplaced=[("EU-4", "duplicate")],
        supplied=SUPPLIED,
    )
    assert found == []


def test_A2_planted_fault_a_step_unit_left_out_with_no_reason_is_listed_for_review() -> None:
    found = steps_account_for_units(
        REQUIRED, cited={"EU-1", "EU-2"}, unplaced=[("EU-3", "rule_only")], supplied=SUPPLIED
    )
    assert [(f.unit_ref, f.action) for f in found] == [("EU-4", REVIEW)]
    assert all(f.verifier == "steps_account_for_units" for f in found)


def test_A2_planted_fault_a_unit_both_cited_and_listed_is_flagged() -> None:
    found = steps_account_for_units(
        REQUIRED,
        cited={"EU-1", "EU-2", "EU-3", "EU-4"},
        unplaced=[("EU-4", "duplicate")],
        supplied=SUPPLIED,
    )
    assert [f.unit_ref for f in found] == ["EU-4"]


def test_A2_planted_fault_a_listed_unit_that_was_never_supplied_is_flagged() -> None:
    found = steps_account_for_units(
        set(), cited=set(), unplaced=[("EU-404", "not_an_action")], supplied=SUPPLIED
    )
    assert [f.unit_ref for f in found] == ["EU-404"]


def test_A2_planted_fault_a_reason_outside_the_code_list_is_flagged() -> None:
    found = steps_account_for_units(
        set(), cited=set(), unplaced=[("EU-9", "felt unimportant")], supplied=SUPPLIED
    )
    assert [f.unit_ref for f in found] == ["EU-9"]
    assert "felt unimportant" not in found[0].reason


def test_D3_the_coded_reasons_are_the_ones_the_prompt_and_the_schema_name() -> None:
    assert UNPLACED_REASONS == (
        "duplicate",
        "not_an_action",
        "form_tick_box",
        "rule_only",
        "other_kind_of_work",
        "outside_this_process",
        "arrow_not_used",
    )
