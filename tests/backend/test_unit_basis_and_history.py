"""The basis "Added by you" and the history action "page_checked" (M5 plan decisions A7 and V8,
R2; spec 01 FND-06, FND-09, FND-11; stories A7 and R2). Test data is synthetic.

"Added by you" is a stored basis allowed only on a unit whose origin is manual, by the same pattern
as "Not recorded" on a reference import. A live or imported unit that carries it is refused, never
repaired, and a write that revalidates refuses it too. "page_checked" is a history action: the
entry accepts it, and nothing else in the review rules changed.
"""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.services import review
from repository.errors import InvalidRecord
from repository.json_store import JsonFileRepository
from repository.models import ADDED_BY_YOU, HistoryEntry, InitiativeRecord
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock


@pytest.fixture
def repository(tmp_path: Path) -> JsonFileRepository:
    return JsonFileRepository(tmp_path, clock=ticking_clock(), new_id=sequential_ids())


@pytest.fixture
def initiative(repository: JsonFileRepository) -> InitiativeRecord:
    return repository.create_initiative("Synthetic initiative")


def test_A7_the_stored_value_is_the_words_added_by_you() -> None:
    assert ADDED_BY_YOU == "Added by you"


def test_A7_a_manual_unit_may_carry_the_basis_added_by_you() -> None:
    unit = make_unit(origin="manual", provenance="Manual", basis=ADDED_BY_YOU, created_by="local")
    assert unit.basis == ADDED_BY_YOU
    assert unit.to_json()["basis"] == "Added by you"


@pytest.mark.parametrize("origin", ["live", "reference_import"])
def test_A7_a_live_or_imported_unit_with_added_by_you_is_refused(origin: str) -> None:
    with pytest.raises(ValidationError) as caught:
        make_unit(origin=origin, basis=ADDED_BY_YOU)
    assert "basis" in str(caught.value) and "manual" in str(caught.value)


def test_A7_the_value_is_not_valid_in_other_fields() -> None:
    with pytest.raises(ValidationError):
        make_unit(origin="manual", provenance=ADDED_BY_YOU)
    with pytest.raises(ValidationError):
        make_unit(origin="manual", confidence=ADDED_BY_YOU)


def test_A7_a_write_that_revalidates_refuses_a_live_unit_with_added_by_you(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    # model_copy skips validation, so this is the careless-copy path: the write must still refuse.
    good = make_unit()
    repository.put_unit(initiative.id, good)
    bad = good.model_copy(update={"id": "STEP-0002", "basis": ADDED_BY_YOU})
    with pytest.raises(InvalidRecord):
        repository.put_unit(initiative.id, bad)
    assert repository.list_units(initiative.id, "process_step") == [good]


def test_A7_a_manual_unit_with_added_by_you_is_stored_and_read_back_unchanged(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    unit = make_unit(origin="manual", provenance="Manual", basis=ADDED_BY_YOU, created_by="local")
    repository.put_unit(initiative.id, unit)
    assert repository.get_unit(initiative.id, "process_step", "STEP-0001") == unit


def test_A7_a_review_edit_cannot_turn_a_live_unit_into_added_by_you() -> None:
    # basis is part of the shared unit shape, so an edit cannot set it.
    with pytest.raises(review.ReviewRuleViolation, match="basis"):
        review.edit(make_unit(), {"basis": ADDED_BY_YOU}, "a reason")


def test_A7_editing_the_label_of_an_added_by_you_unit_keeps_the_basis_and_manual_provenance() -> (
    None
):
    unit = make_unit(origin="manual", provenance="Manual", basis=ADDED_BY_YOU, created_by="local")
    edited = review.edit(unit, {"label": "A clearer label"}, "Clearer", clock=ticking_clock())
    assert (edited.basis, edited.provenance) == (ADDED_BY_YOU, "Manual")


def test_R2_a_history_entry_accepts_the_action_page_checked() -> None:
    entry = HistoryEntry(
        at="2026-11-21T12:00:00.000Z",
        actor="local",
        action="page_checked",
        note="Marked 4 units on page 24 of S1 as checked",
        review_before="not_reviewed",
        review_after="not_reviewed",
        before=None,
        after=None,
    )
    assert entry.action == "page_checked"


def test_R2_a_unit_with_a_page_checked_entry_is_stored_and_read_back(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    unit = make_unit(
        history=[
            {
                "at": "2026-11-21T12:00:00.000Z",
                "actor": "local",
                "action": "page_checked",
                "note": None,
                "review_before": "not_reviewed",
                "review_after": "not_reviewed",
                "before": None,
                "after": None,
            }
        ]
    )
    repository.put_unit(initiative.id, unit)
    stored = repository.get_unit(initiative.id, "process_step", "STEP-0001")
    assert [entry.action for entry in stored.history] == ["page_checked"]


def test_R2_an_unknown_history_action_is_still_refused() -> None:
    with pytest.raises(ValidationError):
        HistoryEntry(
            at="2026-11-21T12:00:00.000Z",
            actor="local",
            action="page_unchecked",  # type: ignore[arg-type]
            note=None,
            review_before="not_reviewed",
            review_after="not_reviewed",
            before=None,
            after=None,
        )


def test_R2_the_review_rules_still_work_on_a_unit_that_carries_a_page_checked_entry() -> None:
    unit = make_unit(
        history=[
            {
                "at": "2026-11-21T12:00:00.000Z",
                "actor": "local",
                "action": "page_checked",
                "note": None,
                "review_before": "not_reviewed",
                "review_after": "not_reviewed",
                "before": None,
                "after": None,
            }
        ]
    )
    accepted = review.accept(unit, clock=ticking_clock())
    assert [entry.action for entry in accepted.history] == ["page_checked", "accept"]
