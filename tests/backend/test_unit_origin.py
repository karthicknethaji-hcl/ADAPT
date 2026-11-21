"""Tests for "Not recorded" and unit origin (M2 change request, decision D1; spec 10 REF-04;
spec 01 FND-06 and FND-09; stories S-F4 and R1).

A unit loaded from the reference data may carry "Not recorded" for basis, confidence and provenance
where the file does not say. A unit from the live pipeline, or one a person made, may not: it is
refused, never repaired (non-negotiable 3). Test data is synthetic.
"""

from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.services import review
from repository.errors import InvalidRecord
from repository.json_store import JsonFileRepository
from repository.models import NOT_RECORDED, InitiativeRecord, Unit
from tests.backend.helpers import make_unit, sequential_ids, ticking_clock

UNRECORDED_FIELDS = ("basis", "confidence", "provenance")


@pytest.fixture
def repository(tmp_path: Path) -> JsonFileRepository:
    return JsonFileRepository(tmp_path, clock=ticking_clock(), new_id=sequential_ids())


@pytest.fixture
def initiative(repository: JsonFileRepository) -> InitiativeRecord:
    return repository.create_initiative("Synthetic initiative")


def _imported(**overrides: Any) -> Unit:
    return make_unit(origin="reference_import", created_by="reference_import:v0.8", **overrides)


@pytest.mark.parametrize("field", UNRECORDED_FIELDS)
def test_REF04_a_reference_import_may_carry_not_recorded_in_each_of_the_three_fields(
    field: str,
) -> None:
    unit = _imported(**{field: NOT_RECORDED})
    assert getattr(unit, field) == NOT_RECORDED


def test_REF04_a_reference_import_may_carry_not_recorded_in_all_three_at_once() -> None:
    unit = _imported(basis=NOT_RECORDED, confidence=NOT_RECORDED, provenance=NOT_RECORDED)
    assert (unit.basis, unit.confidence, unit.provenance) == (NOT_RECORDED,) * 3


@pytest.mark.parametrize("origin", ["live", "manual"])
@pytest.mark.parametrize("field", UNRECORDED_FIELDS)
def test_REF04_a_unit_from_the_live_pipeline_or_a_person_with_not_recorded_is_rejected(
    origin: str, field: str
) -> None:
    with pytest.raises(ValidationError) as caught:
        make_unit(origin=origin, **{field: NOT_RECORDED})
    assert field in str(caught.value)
    assert "reference_import" in str(caught.value)


def test_REF04_a_rejected_live_unit_is_not_repaired_into_a_stored_one(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    # model_copy skips validation, so this is the careless-copy path. The write revalidates, so the
    # bad unit never reaches the disk, and what was stored before stays as it was.
    good = make_unit()
    repository.put_unit(initiative.id, good)
    bad = good.model_copy(update={"id": "STEP-0002", "basis": NOT_RECORDED})
    with pytest.raises(InvalidRecord):
        repository.put_unit(initiative.id, bad)
    assert repository.list_units(initiative.id, "process_step") == [good]


def test_REF04_a_reference_unit_with_not_recorded_is_stored_and_read_back_unchanged(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.update_initiative(initiative.id, lambda r: r.model_copy(update={"reference": True}))
    unit = _imported(basis=NOT_RECORDED, confidence=NOT_RECORDED, provenance=NOT_RECORDED)
    repository.put_unit(initiative.id, unit)
    assert repository.get_unit(initiative.id, "process_step", "STEP-0001") == unit


def test_REF04_an_imported_unit_is_refused_outside_the_reference_initiative(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    # Non-negotiable 4: replayed content is never mixed with anything else.
    with pytest.raises(InvalidRecord, match="only in the reference initiative"):
        repository.put_unit(initiative.id, _imported())
    with pytest.raises(InvalidRecord, match="only in the reference initiative"):
        repository.replace_units(initiative.id, "process_step", [_imported()])
    assert repository.list_units(initiative.id, "process_step") == []


def test_REF04_an_edit_function_cannot_change_a_stored_units_origin(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    repository.put_unit(initiative.id, make_unit())
    with pytest.raises(InvalidRecord, match="origin"):
        repository.update_unit(
            initiative.id,
            "process_step",
            "STEP-0001",
            lambda unit: unit.model_copy(update={"origin": "reference_import"}),
        )
    assert repository.get_unit(initiative.id, "process_step", "STEP-0001").origin == "live"


@pytest.mark.parametrize("origin", ["live", "manual"])
@pytest.mark.parametrize("source", ["", "   "])
def test_FND09_a_unit_from_the_live_pipeline_or_a_person_must_name_its_source(
    origin: str, source: str
) -> None:
    # Non-negotiable 2: every unit has a source ID.
    with pytest.raises(ValidationError) as caught:
        make_unit(origin=origin, source_id=source)
    assert "source_id" in str(caught.value) and "reference_import" in str(caught.value)


def test_REF04_a_reference_import_may_have_no_source_because_the_file_states_none() -> None:
    assert _imported(source_id="").source_id == ""


def test_REF04_changing_a_stored_units_origin_cannot_launder_a_live_unit(
    repository: JsonFileRepository, initiative: InitiativeRecord
) -> None:
    # A live unit cannot be turned into an imported one by an edit: origin is a protected field.
    unit = make_unit()
    with pytest.raises(review.ReviewRuleViolation, match="origin cannot be edited"):
        review.edit(unit, {"origin": "reference_import", "basis": NOT_RECORDED}, "a reason")


def test_REF04_editing_an_imported_unit_with_not_recorded_provenance_marks_it_edited() -> None:
    unit = _imported(provenance=NOT_RECORDED, basis=NOT_RECORDED)
    edited = review.edit(
        unit, {"label": "A better label"}, "Clearer wording", clock=ticking_clock()
    )
    assert edited.provenance == "Edited"
    assert edited.basis == NOT_RECORDED  # an edit does not invent a basis
    assert edited.origin == "reference_import"


def test_FND09_the_origin_is_one_of_three_values() -> None:
    for origin in ("reference_import", "live", "manual"):
        assert make_unit(origin=origin).origin == origin
    with pytest.raises(ValidationError):
        make_unit(origin="imported")
