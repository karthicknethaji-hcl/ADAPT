"""Stories: A5 (a suggested request is shown only if every operation it relies on can pass the V2
rule under the active prompt version) and V2 (under v1, add_step and add_flow cannot pass). Pure."""

from discover.refine_capabilities import (
    ALL_OPERATIONS,
    CAPABILITIES,
    PILLS,
    Pill,
    visible_pills,
)


def test_A5_the_table_says_what_can_pass_under_the_v1_prompt() -> None:
    assert CAPABILITIES[1] == frozenset(
        {"reassign_lane", "reassign_stage", "remove_flow", "reject_step", "add_comment"}
    )
    assert {"add_step", "add_flow"}.isdisjoint(CAPABILITIES[1])
    assert CAPABILITIES[1] < ALL_OPERATIONS


def test_A5_every_pill_names_the_operations_it_relies_on() -> None:
    assert {pill.label: set(pill.relies_on) for pill in PILLS} == {
        "Merge duplicate steps": {"reject_step", "add_comment"},
        "Check the roles": {"reassign_lane", "add_comment"},
        "Suggest missing handovers": {"add_flow"},
    }


def test_A5_under_v1_the_missing_handovers_pill_is_hidden_and_the_other_two_show() -> None:
    assert visible_pills(1) == ["Merge duplicate steps", "Check the roles"]


def test_A5_a_fake_v2_table_that_lets_every_operation_pass_shows_all_three() -> None:
    assert visible_pills(2, {2: ALL_OPERATIONS}) == [
        "Merge duplicate steps",
        "Check the roles",
        "Suggest missing handovers",
    ]


def test_A5_a_pill_needs_every_one_of_its_operations() -> None:
    only_comments = {3: frozenset({"add_comment", "reassign_lane"})}
    assert visible_pills(3, only_comments) == ["Check the roles"]
    one_missing = (Pill("Both", frozenset({"reassign_lane", "add_flow"})),)
    assert visible_pills(1, pills=one_missing) == []


def test_A5_a_version_that_is_not_in_the_table_or_not_known_shows_nothing() -> None:
    assert visible_pills(7) == [] and visible_pills(None) == []
