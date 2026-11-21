"""Tests for the rules behind Home: phases, Next, attention, open items (spec 03 section 5.2,
HOM-04, HOM-13; stories H2 and H6; M2 change request D3, D5, D12). Pure rules, no files."""

import pytest

from app.services import progress
from app.services.progress import (
    InitiativeFacts,
    attention,
    computed_open_item_count,
    next_action,
    open_item_count,
    phase_states,
)

# What the stored data says about the reference initiative: a supplied map, 8 source files, evidence
# units and open items loaded, and nothing confirmed or approved (nothing in M2 writes either).
REFERENCE = InitiativeFacts(
    has_map=True,
    map_supplied=True,
    has_documents=True,
    has_evidence=True,
    open_items=49,
)


def test_H6_the_reference_initiative_is_supplied_in_frame_current_in_discover_and_to_do_after() -> (
    None
):
    assert phase_states(REFERENCE) == ("supplied", "current", "todo", "todo", "todo")


def test_H6_its_next_action_is_confirm_the_baseline_and_it_belongs_in_needs_your_attention() -> (
    None
):
    # Spec 03 line 164 applied as written: the first of the four listed actions. Nothing adjusted.
    assert next_action(REFERENCE) == "Confirm the baseline"
    assert attention(next_action(REFERENCE)) == "Confirm the baseline"


def test_H6_its_open_items_are_the_loaded_count_because_discover_has_been_reached() -> None:
    assert open_item_count(REFERENCE, phase_states(REFERENCE)[1]) == 49


def test_the_phase_vocabulary_is_done_current_supplied_todo_and_nothing_else() -> None:
    seen: set[str] = set()
    for facts in (
        InitiativeFacts(),
        REFERENCE,
        InitiativeFacts(has_map=True, baseline_confirmed=True),
        InitiativeFacts(has_map=True, baseline_confirmed=True, findings_approved=True),
        InitiativeFacts(
            has_map=True, baseline_confirmed=True, findings_approved=True, fit_gap_reviewed=True
        ),
    ):
        seen.update(phase_states(facts))
    assert seen == {"done", "current", "supplied", "todo"}


def test_H2_a_new_initiative_is_in_frame_and_has_to_generate_the_map() -> None:
    facts = InitiativeFacts()
    assert phase_states(facts) == ("current", "todo", "todo", "todo", "todo")
    assert next_action(facts) == "Generate the capability map"
    assert attention(next_action(facts)) is None  # nothing waits on a decision


def test_a_generated_map_that_is_not_confirmed_is_current_not_supplied() -> None:
    facts = InitiativeFacts(has_map=True)
    assert phase_states(facts) == ("current", "todo", "todo", "todo", "todo")
    assert next_action(facts) == "Confirm the baseline"


def test_a_confirmed_baseline_makes_frame_done_and_opens_discover() -> None:
    facts = InitiativeFacts(has_map=True, baseline_confirmed=True)
    assert phase_states(facts) == ("done", "current", "todo", "todo", "todo")
    assert next_action(facts) == "Add documents"
    assert attention("Add documents") is None


@pytest.mark.parametrize(
    ("facts", "expected_next"),
    [
        (InitiativeFacts(), "Generate the capability map"),
        (InitiativeFacts(has_map=True), "Confirm the baseline"),
        (InitiativeFacts(has_map=True, baseline_confirmed=True), "Add documents"),
        (
            InitiativeFacts(has_map=True, baseline_confirmed=True, has_documents=True),
            "Analyse the documents",
        ),
        (
            InitiativeFacts(
                has_map=True, baseline_confirmed=True, has_documents=True, has_evidence=True
            ),
            "Review the findings",
        ),
        (
            InitiativeFacts(
                has_map=True,
                baseline_confirmed=True,
                has_documents=True,
                has_evidence=True,
                findings_approved=True,
            ),
            "Choose a target solution",
        ),
        (
            InitiativeFacts(
                has_map=True,
                baseline_confirmed=True,
                has_documents=True,
                has_evidence=True,
                findings_approved=True,
                target_chosen=True,
            ),
            "Review the fit-gap",
        ),
        (
            InitiativeFacts(
                has_map=True,
                baseline_confirmed=True,
                has_documents=True,
                has_evidence=True,
                findings_approved=True,
                target_chosen=True,
                fit_gap_reviewed=True,
            ),
            None,
        ),
    ],
)
def test_HOM13_the_next_action_follows_the_chain_of_spec_03_in_order(
    facts: InitiativeFacts, expected_next: str | None
) -> None:
    assert next_action(facts) == expected_next


@pytest.mark.parametrize(
    ("action", "belongs"),
    [
        ("Generate the capability map", False),
        ("Confirm the baseline", True),
        ("Add documents", False),
        ("Analyse the documents", False),
        ("Review the findings", True),
        ("Choose a target solution", True),
        ("Review the fit-gap", True),
        (None, False),
    ],
)
def test_HOM04_only_the_four_actions_the_user_decides_or_starts_belong_in_needs_your_attention(
    action: str | None, belongs: bool
) -> None:
    assert attention(action) == (action if belongs else None)


def test_H2_an_initiative_that_has_not_reached_discover_has_no_recorded_open_items_not_zero() -> (
    None
):
    facts = InitiativeFacts()
    assert open_item_count(facts, phase_states(facts)[1]) is None


def test_H2_an_initiative_in_discover_with_no_open_items_has_a_recorded_zero() -> None:
    facts = InitiativeFacts(has_map=True, baseline_confirmed=True, has_evidence=True, open_items=0)
    assert open_item_count(facts, phase_states(facts)[1]) == 0


def test_the_rules_are_deterministic() -> None:
    assert [phase_states(REFERENCE) for _ in range(3)] == [phase_states(REFERENCE)] * 3
    assert progress.PHASES == ("Frame", "Discover", "Design and Validate", "Decide", "Deliver")


def test_decide_and_deliver_are_never_started_in_this_version() -> None:
    everything = InitiativeFacts(
        has_map=True,
        baseline_confirmed=True,
        has_documents=True,
        has_evidence=True,
        findings_approved=True,
        target_chosen=True,
        fit_gap_reviewed=True,
        open_items=7,
    )
    assert phase_states(everything)[3:] == ("todo", "todo")


# --- R12: the computed count, separate from the recorded one (story H6) ---------------------------


def test_H6_the_reference_keeps_its_recorded_count_and_has_no_computed_count_until_computed() -> (
    None
):
    discover = phase_states(REFERENCE)[1]
    assert open_item_count(REFERENCE, discover) == 49  # unchanged: the recorded count
    assert computed_open_item_count(REFERENCE, discover) is None  # never computed: Not recorded


def test_H6_a_computed_zero_is_zero_and_not_the_same_as_never_computed() -> None:
    computed_none = InitiativeFacts(has_evidence=True, open_items=3, computed_open_items=0)
    discover = phase_states(computed_none)[1]
    assert computed_open_item_count(computed_none, discover) == 0
    assert open_item_count(computed_none, discover) == 3


def test_H6_the_computed_count_is_not_recorded_before_discover_is_reached() -> None:
    before = InitiativeFacts(computed_open_items=4)
    assert phase_states(before)[1] == "todo"
    assert computed_open_item_count(before, "todo") is None
    assert computed_open_item_count(before, "current") == 4
