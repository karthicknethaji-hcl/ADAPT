"""Stories: A2 and DIS-15 (Mark This Page as Checked: image-read units only, never one a verifier
rejected, one `page_checked` history entry each with who and when), R2 and V8 (the dialog's counts;
the step stops being "to check" by recomputation; Reset Review returns the units to pending with a
further entry), S-F6 (a change is all or nothing) and FND-11 (review). Everything is synthetic."""

from pathlib import Path

import pytest

from discover.edit_errors import EditConflict
from discover.errors import NoSuchSource
from discover.service import NoSuchPage
from repository.errors import WriteFailed
from repository.models import Unit
from tests.backend.discover_edit_support import IMAGE_STEP, analysed, digest, step_out, stored_file
from tests.backend.helpers import make_unit
from tests.backend.test_discover_service import Rig

VISION_PENDING = "EU-S1-001-02"  # seeded: image-read, waiting, cited by ST-02


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    made = analysed(tmp_path)
    made.repository.update_unit(  # as the pipeline stores a step that rests on an unchecked image
        made.id,
        "process_step",
        IMAGE_STEP,
        lambda u: Unit.from_json({**u.to_json(), "verification": "vision_spot_check_pending"}),
    )
    assert (made.state().sources[0].pages or 0) >= 2
    extra = [
        # a second waiting unit and one a verifier rejected, on page 1 of S1, both image-read
        ("EU-S1-001-04", "p. 1", "vision", "vision_spot_check_pending"),
        ("EU-S1-001-05", "p. 1", "vision", "rejected"),
        # a text unit on the same page, and an image-read one on page 2
        ("EU-S1-001-06", "p. 1", "text", "verified"),
        ("EU-S1-002-01", "p. 2", "vision", "vision_spot_check_pending"),
    ]
    for unit_id, location, mode, verification in extra:
        made.repository.put_unit(
            made.id,
            make_unit(
                id=unit_id,
                kind="evidence_unit",
                source_id="S1",
                location=location,
                mode=mode,
                verification=verification,
                placement=None,
            ),
        )
    return made


def evidence(rig: Rig, unit_id: str) -> Unit:
    return rig.repository.get_unit(rig.id, "evidence_unit", unit_id)


def test_R2_confirm_false_only_counts_and_changes_nothing(rig: Rig, tmp_path: Path) -> None:
    path = stored_file(tmp_path, rig.id, "units/evidence_unit.json")
    before = digest(path)
    result = rig.service.check_page(rig.id, "S1", 1, confirm=False)
    assert (result.units_affected, result.units_rejected_on_page, result.applied) == (2, 1, False)
    assert digest(path) == before


def test_R2_only_image_read_units_waiting_for_a_check_on_that_page_are_marked(rig: Rig) -> None:
    result = rig.service.check_page(rig.id, "S1", 1, confirm=True)
    assert (result.units_affected, result.units_rejected_on_page, result.applied) == (2, 1, True)
    for unit_id in (VISION_PENDING, "EU-S1-001-04"):
        unit = evidence(rig, unit_id)
        assert unit.verification == "verified_by_human"
        assert (unit.reviewed_by, unit.review) == ("local", "not_reviewed")
        assert unit.reviewed_at is not None
    assert evidence(rig, "EU-S1-001-05").verification == "rejected"  # never marked
    assert evidence(rig, "EU-S1-001-05").history == []
    assert evidence(rig, "EU-S1-001-06").history == []  # a text unit is not image-read
    assert evidence(rig, "EU-S1-002-01").verification == "vision_spot_check_pending"  # page 2


def test_V8_each_marked_unit_gets_one_page_checked_entry_with_who_and_when_and_not_accept(
    rig: Rig,
) -> None:
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    unit = evidence(rig, VISION_PENDING)
    (entry,) = unit.history
    assert entry.action == "page_checked" and entry.actor == "local"
    assert entry.at == unit.reviewed_at
    assert entry.before == {"verification": "vision_spot_check_pending"}
    assert entry.after == {"verification": "verified_by_human"}
    assert (entry.review_before, entry.review_after) == ("not_reviewed", "not_reviewed")


def test_R2_a_second_confirm_marks_nothing_and_adds_no_entry(rig: Rig) -> None:
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    again = rig.service.check_page(rig.id, "S1", 1, confirm=True)
    assert (again.units_affected, again.applied) == (0, False)
    assert len(evidence(rig, VISION_PENDING).history) == 1


def test_R2_a_step_that_rested_only_on_those_units_stops_being_to_check_by_recomputation(
    rig: Rig, tmp_path: Path
) -> None:
    steps = stored_file(tmp_path, rig.id, "units/process_step.json")
    before = digest(steps)
    assert step_out(rig, IMAGE_STEP).flag_words == ["Image Page to Check"]
    details = rig.service.step_details(rig.id, IMAGE_STEP)
    assert details.verification == "vision_spot_check_pending"
    assert [(p.page, p.units_to_check, p.checked) for p in details.page_checks] == [(1, 2, False)]
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    assert digest(steps) == before  # nothing is stored on the step
    shown = step_out(rig, IMAGE_STEP)
    assert shown.flag_words == [] and shown.needs_review is False
    details = rig.service.step_details(rig.id, IMAGE_STEP)
    assert details.verification == "verified_by_human"
    assert details.provenance_text == "Automated"
    assert [(p.units_to_check, p.checked) for p in details.page_checks] == [(0, True)]
    assert not any(not check.ok for check in details.checks)
    state = rig.service.state(rig.id).findings
    assert state is not None and state.needs_review == 1  # only ST-03 (outside the map) is left


def test_R2_reset_review_returns_the_page_s_units_to_pending_and_both_entries_stay(
    rig: Rig,
) -> None:
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    rig.service.review_step(rig.id, IMAGE_STEP, "accept", None)
    details = rig.service.review_step(rig.id, IMAGE_STEP, "reset", None)
    assert details.review == "not_reviewed"
    unit = evidence(rig, VISION_PENDING)
    assert unit.verification == "vision_spot_check_pending" and unit.reviewed_by is None
    assert [e.action for e in unit.history] == ["page_checked", "reset"]
    assert "ST-02" in (unit.history[-1].note or "")
    # only the units the step relied on go back: another unit of the page keeps its check
    assert evidence(rig, "EU-S1-001-04").verification == "verified_by_human"
    assert step_out(rig, IMAGE_STEP).flag_words == ["Image Page to Check"]
    assert evidence(rig, "EU-S1-002-01").history == []  # a page the step does not cite


def test_R2_reset_with_a_checked_page_and_no_review_withdraws_the_check_only(rig: Rig) -> None:
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    assert rig.service.step_details(rig.id, IMAGE_STEP).can_reset is True
    rig.service.review_step(rig.id, IMAGE_STEP, "reset", None)
    assert evidence(rig, VISION_PENDING).verification == "vision_spot_check_pending"
    assert rig.repository.get_unit(rig.id, "process_step", IMAGE_STEP).history == []
    with pytest.raises(EditConflict, match="has not been reviewed"):
        rig.service.review_step(rig.id, IMAGE_STEP, "reset", None)


def test_SF6_a_failed_write_while_checking_a_page_marks_nothing(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def failing(*_args: object, **_kwargs: object) -> None:
        raise WriteFailed("units/evidence_unit.json", "the disk is full", retryable=False)

    monkeypatch.setattr(rig.repository, "replace_units", failing)
    with pytest.raises(WriteFailed):
        rig.service.check_page(rig.id, "S1", 1, confirm=True)
    monkeypatch.undo()
    assert evidence(rig, VISION_PENDING).history == []
    assert rig.service.check_page(rig.id, "S1", 1, confirm=False).units_affected == 2


def test_SF6_a_failed_second_write_of_a_reset_leaves_the_review_and_the_check_as_they_were(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    rig.service.review_step(rig.id, IMAGE_STEP, "accept", None)
    real = rig.repository.replace_units

    def failing(initiative_id: str, kind: str, units: object) -> None:
        if kind == "evidence_unit":
            raise WriteFailed("units/evidence_unit.json", "the disk is full", retryable=False)
        real(initiative_id, kind, units)  # type: ignore[arg-type]

    monkeypatch.setattr(rig.repository, "replace_units", failing)
    with pytest.raises(WriteFailed):
        rig.service.review_step(rig.id, IMAGE_STEP, "reset", None)
    monkeypatch.undo()
    assert rig.repository.get_unit(rig.id, "process_step", IMAGE_STEP).review == "accepted"
    assert evidence(rig, VISION_PENDING).verification == "verified_by_human"


def test_DIS15_a_source_or_page_that_does_not_exist_is_refused(rig: Rig) -> None:
    with pytest.raises(NoSuchSource):
        rig.service.check_page(rig.id, "S9", 1, confirm=False)
    with pytest.raises(NoSuchPage):
        rig.service.check_page(rig.id, "S1", 9999, confirm=False)
    with pytest.raises(NoSuchPage):
        rig.service.check_page(rig.id, "S1", 0, confirm=True)


def test_R2_a_page_with_no_image_read_unit_counts_zero_and_nothing_is_applied(rig: Rig) -> None:
    result = rig.service.check_page(rig.id, "S1", 3, confirm=True)
    assert (result.units_affected, result.units_rejected_on_page, result.applied) == (0, 0, False)
