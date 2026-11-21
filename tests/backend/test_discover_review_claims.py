"""Stories: S-F4, S-F5 and D2 (M5 review, finding 10): a stored claim must stay true. After a person
changes a Not Supplied item its provenance is Edited; an image-read unit's rule-derived confidence
is worked out again when a person's page check verifies it (and when the check is withdrawn); and
the documents and their roles cannot change once the analysis has built the map, because a Retry
would then refuse to run. Everything is synthetic; no test here reaches the network."""

from pathlib import Path
from typing import Any

import pytest

from discover.assemble import rule_confidence
from discover.schemas import DispositionBody
from discover.service import MapAlreadyBuilt
from repository.models import Unit
from tests.backend.discover_edit_support import analysed, reference
from tests.backend.test_discover_api import Api
from tests.backend.test_discover_edit_api import analysed as api_analysed
from tests.backend.test_discover_review_reference import vision_unit
from tests.backend.test_discover_service import S2_PDF, Rig, fixture

VISION = "EU-S1-001-02"  # image-read, waiting for a check, in the seeded analysis
REFUSAL = (
    "Documents and roles cannot be changed after the analysis has built the map. "
    "Nothing was changed."
)


def as_rule_derived(rig: Rig, unit_id: str, confidence: str) -> None:
    """The unit as the analysis stores it: its confidence is rule-derived."""

    def change(u: Unit) -> Unit:
        return Unit.from_json(
            {**u.to_json(), "confidence": confidence, "confidence_source": "rule"}
        )

    rig.repository.update_unit(rig.id, "evidence_unit", unit_id, change)


def unit_of(rig: Rig, unit_id: str) -> Unit:
    return rig.repository.get_unit(rig.id, "evidence_unit", unit_id)


# --- (a) a Not Supplied item a person changed ----------------------------------------------------


def test_S_F5_a_live_item_a_person_changed_is_stored_as_edited_not_automated(
    tmp_path: Path,
) -> None:
    rig = analysed(tmp_path)
    assert rig.store.read_open_items(rig.id).items[0].provenance == "Automated"
    changed = rig.service.edit_item(
        rig.id, "NS-01", DispositionBody(disposition="Decide", reason="The owner decides")
    )
    stored = rig.store.read_open_items(rig.id).items[0]
    assert stored.provenance == "Edited"
    assert changed.provenance == "Edited"
    assert changed.provenance_wording == "Proposed by the model, changed by you"
    assert changed.provenance_text == "Proposed by the model, changed by you"
    # What the model proposed stays as proposed.
    assert stored.disposition_proposal == "Needed" and stored.disposition == "Decide"
    # And the state the screen reads says the same.
    shown = rig.state().mentioned_not_supplied
    assert shown is not None and shown[0].provenance == "Edited"
    assert shown[0].provenance_wording == "Proposed by the model, changed by you"


def test_S_F5_an_item_nobody_changed_keeps_the_wording_checked_by_script(tmp_path: Path) -> None:
    shown = analysed(tmp_path).state().mentioned_not_supplied
    assert shown is not None
    assert (shown[0].provenance, shown[0].provenance_wording) == (
        "Automated",
        "Proposed by the model, checked by script",
    )


# --- (b) the confidence of an image-read unit -----------------------------------------------------


def test_S_F4_a_page_check_works_the_units_confidence_out_again_and_a_withdrawal_undoes_it(
    tmp_path: Path,
) -> None:
    rig = analysed(tmp_path)
    as_rule_derived(rig, VISION, "Low")
    assert unit_of(rig, VISION).confidence == "Low"
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    checked = unit_of(rig, VISION)
    assert checked.verification == "verified_by_human"
    assert checked.confidence == "High"  # no longer "only unchecked image-read"
    assert (checked.model_extra or {})["confidence_source"] == "rule"
    # Reset Review of a step that cites it withdraws the check, and the confidence follows.
    rig.service.review_step(rig.id, "ST-02", "reset", None)
    again = unit_of(rig, VISION)
    assert again.verification == "vision_spot_check_pending" and again.confidence == "Low"


def test_S_F4_the_history_of_a_page_check_is_unchanged_by_the_recomputation(
    tmp_path: Path,
) -> None:
    rig = analysed(tmp_path)
    as_rule_derived(rig, VISION, "Low")
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    (entry,) = unit_of(rig, VISION).history
    assert entry.action == "page_checked"
    assert entry.before == {"verification": "vision_spot_check_pending"}


def test_S_F4_a_confidence_that_was_not_rule_derived_is_left_alone(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    before = unit_of(rig, VISION).confidence  # the seeded unit has no rule-derived marker
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    assert unit_of(rig, VISION).confidence == before


def test_S_F4_a_reference_unit_keeps_its_recorded_confidence_when_its_page_is_checked(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path)
    ref = reference(rig)
    recorded = Unit.from_json({**vision_unit().to_json(), "confidence": "Medium"})
    evidence = rig.repository.list_units(ref, "evidence_unit")
    rig.repository.replace_units(ref, "evidence_unit", [*evidence, recorded])
    rig.service.check_page(ref, "1A", 4, confirm=True)
    after = rig.repository.get_unit(ref, "evidence_unit", "EU-1A-004-01")
    assert after.verification == "verified_by_human" and after.confidence == "Medium"


def test_S_F4_the_rule_gives_low_to_a_rejected_unit_and_an_unchecked_image_and_high_otherwise() -> (
    None
):
    assert rule_confidence("vision", "vision_spot_check_pending") == "Low"
    assert rule_confidence("vision", "rejected") == "Low"
    assert rule_confidence("text", "rejected") == "Low"
    assert rule_confidence("vision", "verified_by_human") == "High"
    assert rule_confidence("text", "verified") == "High"


# --- (c) documents and roles after the map is built -----------------------------------------------


def test_D2_a_source_cannot_be_added_after_the_analysis_has_built_the_map(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    before = rig.repository.change_marker(rig.id)
    with pytest.raises(MapAlreadyBuilt) as refused:
        rig.service.add_source(rig.id, S2_PDF, fixture(S2_PDF))
    assert str(refused.value) == REFUSAL
    assert rig.repository.change_marker(rig.id) == before
    assert [s.id for s in rig.state().sources] == ["S1"]


def test_D2_a_role_cannot_be_changed_after_the_analysis_has_built_the_map(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    before = rig.repository.change_marker(rig.id)
    with pytest.raises(MapAlreadyBuilt, match="cannot be changed after the analysis"):
        rig.service.set_role(rig.id, "S1", "Target")
    assert rig.repository.change_marker(rig.id) == before
    assert rig.state().sources[0].role == "As-Is"


def test_D2_before_the_map_is_built_sources_and_roles_can_still_change(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.add()
    rig.service.set_role(rig.id, "S1", "Target")
    rig.service.add_source(rig.id, S2_PDF, fixture(S2_PDF))
    assert [s.id for s in rig.state().sources] == ["S1", "S2"]
    # Only the map counts: a later stage marked on its own does not close the documents.
    rig.store.mark_complete(rig.id, "items")
    rig.service.set_role(rig.id, "S2", "Target")


def test_D2_the_refusal_is_a_409_over_http(tmp_path: Path) -> None:
    api = Api(tmp_path)
    initiative_id = api_analysed(api)
    response: Any = api.client.patch(
        api.url(initiative_id, "/sources/S1"),
        json={"role": "Target"},
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 409 and response.json()["detail"] == REFUSAL
    upload = api.upload(initiative_id, fixture(S2_PDF), name="two.pdf")
    assert upload.status_code == 409 and upload.json()["detail"] == REFUSAL
