"""Review rules. Stories: S-F5 (FND-11) and U2 (USR-03). Decisions: change request items 3 and 4.

These test the rules as service functions. No screen exists yet, so S-F5 and U2 are covered at the
service and repository level only; the Evidence panel arrives in M1b (display only) and M5.
"""

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue, ValidationError

from app.services import review
from app.services.review import (
    EDITABLE_SHARED_FIELDS,
    SHARED_FIELDS,
    ReviewRuleViolation,
    is_counted,
)
from repository.json_store import JsonFileRepository
from repository.models import Unit
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock

AT = "2026-11-21T13:00:00.000Z"


def _at() -> str:
    return AT


UNKNOWN: dict[str, JsonValue] = {
    "disposition": None,
    "tags": ["a", {"b": 1.5}],
    "nested": {"deep": [1, 2, 3]},
    "count": 1,
}


def _with_unknown_fields() -> Unit:
    return Unit.from_json(make_unit().to_json() | UNKNOWN)


# --- Accept --------------------------------------------------------------------------------------


def test_S_F5_accept_marks_the_unit_accepted_and_records_who_and_when() -> None:
    unit = make_unit()
    done = review.accept(unit, clock=_at)
    assert (done.review, done.reviewed_by, done.reviewed_at) == ("accepted", "local", AT)
    assert done.provenance == "Automated"
    entry = done.history[-1]
    assert (entry.action, entry.actor, entry.at, entry.note) == ("accept", "local", AT, None)
    assert (entry.review_before, entry.review_after) == ("not_reviewed", "accepted")
    assert (entry.before, entry.after) == (None, None)
    assert unit.review == "not_reviewed"  # the input is never changed
    assert unit.history == []


def test_S_F5_accepting_an_accepted_unit_is_refused_and_nothing_is_recorded() -> None:
    accepted = review.accept(make_unit(), clock=_at)
    with pytest.raises(ReviewRuleViolation) as caught:
        review.accept(accepted, clock=_at)
    assert "already accepted" in str(caught.value)
    assert "not changed" in str(caught.value)


# --- Edit ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("reason", ["", "   ", "\n\t "])
def test_S_F5_an_edit_without_a_reason_is_refused(reason: str) -> None:
    with pytest.raises(ReviewRuleViolation) as caught:
        review.edit(make_unit(), {"label": "New"}, reason)
    assert "reason is required" in str(caught.value)


def test_S_F5_an_edit_is_saved_and_the_original_stays_in_history() -> None:
    unit = make_unit(label="Original label")
    edited = review.edit(unit, {"label": "Better label"}, "  Wording was unclear  ", clock=_at)
    assert edited.label == "Better label"
    assert (edited.review, edited.provenance) == ("edited", "Edited")
    assert (edited.reviewed_by, edited.reviewed_at) == ("local", AT)
    entry = edited.history[-1]
    assert entry.action == "edit"
    assert entry.note == "Wording was unclear"
    assert entry.before == {"label": "Original label"}
    assert entry.after == {"label": "Better label"}
    assert (entry.review_before, entry.review_after) == ("not_reviewed", "edited")
    assert unit.label == "Original label"


def test_S_F5_a_second_edit_keeps_every_earlier_original() -> None:
    first = review.edit(make_unit(label="One"), {"label": "Two"}, "r1", clock=_at)
    second = review.edit(first, {"label": "Three"}, "r2", clock=_at)
    assert [entry.before for entry in second.history] == [{"label": "One"}, {"label": "Two"}]
    assert [entry.after for entry in second.history] == [{"label": "Two"}, {"label": "Three"}]


@pytest.mark.parametrize("field", sorted(SHARED_FIELDS - EDITABLE_SHARED_FIELDS))
def test_S_F5_every_protected_field_is_refused(field: str) -> None:
    # The excerpt stays verbatim for the quote verifier; version, review and history are the
    # product's own bookkeeping. Only the label and pass-through fields can be edited.
    unit = make_unit()
    with pytest.raises(ReviewRuleViolation) as caught:
        review.edit(unit, {field: unit.to_json()[field]}, "a reason")
    assert f"{field} cannot be edited" in str(caught.value)


def test_S_F5_the_label_is_the_only_shared_field_that_can_be_edited() -> None:
    assert {"label"} == EDITABLE_SHARED_FIELDS


def test_S_F5_a_pass_through_field_can_be_edited_and_a_new_one_added() -> None:
    unit = _with_unknown_fields()
    edited = review.edit(
        unit, {"disposition": "Standard Fit", "stage": "Approve"}, "set by reviewer", clock=_at
    )
    entry = edited.history[-1]
    assert entry.before == {"disposition": None, "stage": None}
    assert entry.after == {"disposition": "Standard Fit", "stage": "Approve"}
    assert edited.to_json()["disposition"] == "Standard Fit"
    assert edited.to_json()["stage"] == "Approve"


def test_S_F5_a_new_field_name_must_be_a_plain_lowercase_name() -> None:
    with pytest.raises(ReviewRuleViolation) as caught:
        review.edit(make_unit(), {"Bad-Name": 1}, "a reason")
    assert "new field name" in str(caught.value)


def test_S_F5_an_edit_that_would_break_the_unit_shape_is_refused() -> None:
    with pytest.raises(ReviewRuleViolation) as caught:
        review.edit(make_unit(), {"label": 5}, "a reason")
    assert "label" in str(caught.value)
    assert "not changed" in str(caught.value)


def test_S_F5_an_edit_that_changes_nothing_is_refused() -> None:
    unit = make_unit(label="Same")
    with pytest.raises(ReviewRuleViolation):
        review.edit(unit, {"label": "Same"}, "a reason")
    with pytest.raises(ReviewRuleViolation):
        review.edit(unit, {}, "a reason")


def test_S_F5_json_equality_is_used_so_true_is_a_change_from_one() -> None:
    unit = _with_unknown_fields()  # count is the integer 1
    edited = review.edit(unit, {"count": True}, "a reason", clock=_at)
    assert edited.to_json()["count"] is True


# --- Reject --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("note", "stored"), [(None, None), ("  ", None), (" too vague ", "too vague")]
)
def test_S_F5_reject_keeps_the_unit_and_a_reason_is_optional_and_recorded_when_given(
    note: str | None, stored: str | None
) -> None:
    unit = make_unit()
    rejected = review.reject(unit, note, clock=_at)
    assert rejected.review == "rejected"  # still a unit: it stays visible, marked rejected
    assert rejected.label == unit.label
    assert (rejected.reviewed_by, rejected.reviewed_at) == ("local", AT)
    assert rejected.history[-1].note == stored
    assert rejected.verification == "verified"  # a person's reject is not a verifier verdict
    assert not is_counted(rejected)


def test_S_F5_rejecting_a_rejected_unit_is_refused() -> None:
    with pytest.raises(ReviewRuleViolation):
        review.reject(review.reject(make_unit(), clock=_at), clock=_at)


def test_S_F5_accept_edit_reject_and_comment_work_from_every_state_and_each_does_its_job() -> None:
    starts = [
        make_unit(),
        review.accept(make_unit(), clock=_at),
        review.reject(make_unit(), clock=_at),
        review.edit(make_unit(), {"label": "x"}, "r", clock=_at),
    ]
    for start in starts:
        commented = review.comment(start, "a note", clock=_at)
        assert (commented.review, commented.history[-1].action) == (start.review, "comment")
        edited = review.edit(start, {"label": "y"}, "r", clock=_at)
        assert (edited.review, edited.label) == ("edited", "y")
        if start.review != "accepted":
            assert review.accept(start, clock=_at).review == "accepted"
        if start.review != "rejected":
            assert review.reject(start, clock=_at).review == "rejected"
        assert len(commented.history) == len(start.history) + 1


# --- Reset ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("how", ["accept", "reject", "edit"])
def test_S_F5_reset_returns_the_unit_to_not_reviewed(how: str) -> None:
    unit = make_unit()
    reviewed = {
        "accept": lambda: review.accept(unit, clock=_at),
        "reject": lambda: review.reject(unit, clock=_at),
        "edit": lambda: review.edit(unit, {"label": "Edited"}, "reason", clock=_at),
    }[how]()
    reset = review.reset(reviewed, clock=_at)
    assert reset.review == "not_reviewed"
    assert (reset.reviewed_by, reset.reviewed_at) == (None, None)
    entry = reset.history[-1]
    assert (entry.action, entry.actor) == ("reset", "local")
    assert (entry.review_before, entry.review_after) == (reviewed.review, "not_reviewed")
    assert is_counted(reset)


def test_S_F5_reset_changes_the_review_state_only_so_an_edit_and_its_provenance_stay() -> None:
    edited = review.edit(make_unit(label="Original"), {"label": "Edited"}, "reason", clock=_at)
    reset = review.reset(edited, clock=_at)
    assert reset.label == "Edited"  # the content stays; the prototype's Reset would revert it
    assert reset.provenance == "Edited"
    assert [entry.action for entry in reset.history] == ["edit", "reset"]
    assert reset.history[0].before == {"label": "Original"}  # the original is still in history


def test_S_F5_resetting_a_unit_that_was_never_reviewed_is_refused() -> None:
    with pytest.raises(ReviewRuleViolation) as caught:
        review.reset(make_unit(), clock=_at)
    assert "has not been reviewed" in str(caught.value)


# --- Comment -------------------------------------------------------------------------------------


@pytest.mark.parametrize("text", ["", "   "])
def test_S_F5_an_empty_comment_is_refused(text: str) -> None:
    with pytest.raises(ReviewRuleViolation):
        review.comment(make_unit(), text)


def test_S_F5_a_comment_adds_history_and_changes_nothing_else() -> None:
    rejected = review.reject(make_unit(), clock=_at)
    commented = review.comment(rejected, "  Ask the owner  ", clock=_at)
    assert commented.review == "rejected"
    assert (commented.reviewed_by, commented.reviewed_at) == (rejected.reviewed_by, AT)
    entry = commented.history[-1]
    assert (entry.action, entry.note) == ("comment", "Ask the owner")
    assert entry.review_before == entry.review_after == "rejected"
    assert commented.model_dump(exclude={"history"}) == rejected.model_dump(exclude={"history"})


# --- Counting, the actor, history, pass-through ------------------------------------------------


@pytest.mark.parametrize(
    ("overrides", "counted"),
    [
        ({}, True),
        ({"review": "accepted"}, True),
        ({"review": "edited"}, True),
        ({"review": "rejected"}, False),
        ({"verification": "rejected"}, False),
        ({"review": "rejected", "verification": "rejected"}, False),
        ({"review": "accepted", "verification": "rejected"}, False),
        ({"verification": "vision_spot_check_pending"}, True),
    ],
)
def test_S_F5_is_counted_is_false_for_a_unit_rejected_by_a_person_or_a_verifier(
    overrides: dict[str, Any], counted: bool
) -> None:
    assert is_counted(make_unit(**overrides)) is counted


def test_U2_every_change_records_the_local_actor() -> None:
    unit = make_unit()
    steps = [
        review.comment(unit, "n", clock=_at),
    ]
    steps.append(review.edit(steps[-1], {"label": "x"}, "r", clock=_at))
    steps.append(review.reject(steps[-1], clock=_at))
    steps.append(review.reset(steps[-1], clock=_at))
    steps.append(review.accept(steps[-1], clock=_at))
    final = steps[-1]
    assert [entry.actor for entry in final.history] == ["local"] * 5
    assert [entry.action for entry in final.history] == [
        "comment",
        "edit",
        "reject",
        "reset",
        "accept",
    ]
    assert final.reviewed_by == "local"


def test_U2_the_actor_is_a_parameter_so_a_later_build_can_name_a_real_one() -> None:
    accepted = review.accept(make_unit(), actor="someone-else", clock=_at)
    assert accepted.reviewed_by == "someone-else"
    assert accepted.history[-1].actor == "someone-else"


def test_S_F5_history_entries_use_the_clock_in_order() -> None:
    clock = ticking_clock()
    unit = review.comment(make_unit(), "a", clock=clock)
    unit = review.comment(unit, "b", clock=clock)
    assert [entry.at for entry in unit.history] == [
        "2026-11-21T12:00:00.001Z",
        "2026-11-21T12:00:00.002Z",
    ]


def test_S_F5_a_unit_is_immutable() -> None:
    unit = make_unit()
    with pytest.raises(ValidationError):
        unit.label = "changed in place"  # type: ignore[misc]


def test_FND09_unknown_fields_survive_every_review_action_with_identical_values() -> None:
    unit = _with_unknown_fields()
    actions: list[Callable[[Unit], Unit]] = [
        lambda u: review.accept(u, clock=_at),
        lambda u: review.comment(u, "n", clock=_at),
        lambda u: review.edit(u, {"label": "x"}, "r", clock=_at),
        lambda u: review.reject(u, clock=_at),
        lambda u: review.reset(u, clock=_at),
    ]
    for action in actions:
        unit = action(unit)
        stored = unit.to_json()
        for name, value in UNKNOWN.items():
            assert stored[name] == value
            assert type(stored[name]) is type(value)


def test_S_F5_a_reviewed_unit_is_saved_and_read_back_with_its_history(tmp_path: Path) -> None:
    repository = JsonFileRepository(
        tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids()
    )
    initiative = repository.create_initiative("Synthetic")
    edited = review.edit(_with_unknown_fields(), {"label": "Edited"}, "reason", clock=_at)
    repository.put_unit(initiative.id, edited)
    stored = repository.get_unit(initiative.id, "process_step", "STEP-0001")
    assert stored == edited
    assert stored.history[0].before == {"label": "Synthetic step label"}
    rejected = review.reject(stored, "no", clock=_at)
    repository.put_unit(initiative.id, rejected)
    [only] = repository.list_units(initiative.id, "process_step")
    assert only.review == "rejected"  # it stays in the list: visible, marked rejected
    assert [entry.action for entry in only.history] == ["edit", "reject"]


# --- A unit that failed a verifier, and a unit a person added --------------------------------


@pytest.mark.parametrize("action", ["accept", "edit"])
def test_FND10_a_unit_that_failed_a_verifier_cannot_be_accepted_or_edited(action: str) -> None:
    unit = make_unit(verification="rejected")
    with pytest.raises(ReviewRuleViolation) as caught:
        if action == "accept":
            review.accept(unit, clock=_at)
        else:
            review.edit(unit, {"label": "repaired"}, "a reason", clock=_at)
    assert "not repaired" in str(caught.value)
    assert "not changed" in str(caught.value)


def test_FND10_a_unit_that_failed_a_verifier_can_still_be_rejected_commented_and_reset() -> None:
    unit = make_unit(verification="rejected")
    rejected = review.reject(unit, "I agree", clock=_at)
    commented = review.comment(rejected, "see the page", clock=_at)
    reset = review.reset(commented, clock=_at)
    assert [entry.action for entry in reset.history] == ["reject", "comment", "reset"]
    assert reset.verification == "rejected"
    assert not is_counted(reset)  # the verifier's verdict stands whatever a person does


def test_S_F5_editing_a_unit_a_person_added_keeps_its_provenance_manual() -> None:
    manual = make_unit(provenance="Manual", created_by="local")
    edited = review.edit(manual, {"label": "Corrected"}, "typo", clock=_at)
    assert (edited.provenance, edited.review) == ("Manual", "edited")
    assert review.reset(edited, clock=_at).provenance == "Manual"
    automated = review.edit(make_unit(), {"label": "Corrected"}, "typo", clock=_at)
    assert automated.provenance == "Edited"


# --- Reviewing a stored unit, under the repository's lock -------------------------------------


@pytest.fixture
def stored(tmp_path: Path) -> tuple[JsonFileRepository, str]:
    repository = JsonFileRepository(
        tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids()
    )
    initiative = repository.create_initiative("Synthetic")
    repository.put_unit(initiative.id, make_unit())
    return repository, initiative.id


def test_S_F5_a_stored_unit_is_reviewed_through_the_repository_and_saved(
    stored: tuple[JsonFileRepository, str],
) -> None:
    repository, initiative_id = stored
    updated = repository.update_unit(
        initiative_id, "process_step", "STEP-0001", lambda unit: review.accept(unit)
    )
    assert updated.review == "accepted"
    assert repository.get_unit(initiative_id, "process_step", "STEP-0001") == updated


def test_S_F5_a_refused_review_leaves_the_stored_file_unchanged(
    stored: tuple[JsonFileRepository, str], tmp_path: Path
) -> None:
    repository, initiative_id = stored
    path = tmp_path / "data" / "initiatives" / initiative_id / "units" / "process_step.json"
    before = path.read_bytes()
    with pytest.raises(ReviewRuleViolation):
        repository.update_unit(
            initiative_id, "process_step", "STEP-0001", lambda unit: review.reset(unit)
        )
    assert path.read_bytes() == before


def test_S_F5_simultaneous_reviews_of_one_stored_unit_lose_none(
    stored: tuple[JsonFileRepository, str],
) -> None:
    repository, initiative_id = stored
    count = 25
    barrier = threading.Barrier(count)

    def add_comment(number: int) -> None:
        barrier.wait()
        repository.update_unit(
            initiative_id,
            "process_step",
            "STEP-0001",
            lambda unit: review.comment(unit, f"note {number}"),
        )

    with ThreadPoolExecutor(max_workers=count) as pool:
        list(pool.map(add_comment, range(count)))
    unit = repository.get_unit(initiative_id, "process_step", "STEP-0001")
    assert sorted(entry.note or "" for entry in unit.history) == sorted(
        f"note {number}" for number in range(count)
    )


def test_S_F5_an_existing_pass_through_field_can_be_edited_whatever_its_name() -> None:
    # The new-field-name rule applies only to a name the unit does not have yet.
    unit = Unit.from_json(make_unit().to_json() | {"gapType": "Process"})
    edited = review.edit(unit, {"gapType": "Data"}, "corrected", clock=_at)
    assert edited.to_json()["gapType"] == "Data"
    assert edited.history[-1].before == {"gapType": "Process"}
    with pytest.raises(ReviewRuleViolation):
        review.edit(unit, {"newGapType": "x"}, "a reason", clock=_at)
