"""Stories: REF-09 and FND-11 (M5 review, finding 4): the reference initiative's loaded data is
edited IN PLACE, and the recorded original is kept in the unit's history; no other stored file is
changed. Spec 10 R4 says "the loaded data is unchanged in history", and the existing review rule
keeps originals in history, so these tests pin that behaviour for the three edits a person can
make to reference data: a step, a page check and a Not Supplied item. The plan's copy-on-write
overlay (plan section 5) is NOT built; that variance is written in the build record as a decision
for Nethaji. Everything is synthetic; no test here reaches the network."""

from pathlib import Path

import pytest

from discover.schemas import DispositionBody, StepEditBody
from repository.models import Unit
from tests.backend.discover_edit_support import digest, reference, stored_file
from tests.backend.helpers import make_unit
from tests.backend.test_discover_service import Rig

FILES = [
    "units/process_step.json",
    "units/process_flow.json",
    "units/evidence_unit.json",
    "units/open_item.json",
    "records/stages.json",
    "records/lanes.json",
    "records/handovers.json",
    "records/control_paths.json",
    "records/sources.json",
    "records/page_coverage.json",
]


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path)


def digests(tmp_path: Path, initiative_id: str) -> dict[str, str]:
    return {name: digest(stored_file(tmp_path, initiative_id, name)) for name in FILES}


def changed_files(before: dict[str, str], after: dict[str, str]) -> set[str]:
    return {name for name in FILES if before[name] != after[name]}


def test_REF09_a_reference_step_edit_keeps_the_recorded_original_in_history_and_changes_one_file(
    rig: Rig, tmp_path: Path
) -> None:
    ref = reference(rig)
    before = digests(tmp_path, ref)
    rig.service.edit_step(
        ref, "CW-01", StepEditBody(label="A corrected label", lane="PIS", reason="Wrong lane")
    )
    unit = rig.repository.get_unit(ref, "process_step", "CW-01")
    assert unit.label == "A corrected label" and unit.origin == "reference_import"
    (entry,) = unit.history
    assert entry.action == "edit" and entry.actor == "local" and entry.note == "Wrong lane"
    assert entry.before == {"label": "Synthetic label CW-01", "lane": "RA"}
    assert entry.after == {"label": "A corrected label", "lane": "PIS"}
    assert changed_files(before, digests(tmp_path, ref)) == {"units/process_step.json"}
    # The sibling step is as it was loaded.
    other = rig.repository.get_unit(ref, "process_step", "CW-02")
    assert other.history == [] and other.label == "Synthetic label CW-02"


def vision_unit() -> Unit:
    return make_unit(
        id="EU-1A-004-01",
        kind="evidence_unit",
        source_id="1A",
        location="s4",
        origin="reference_import",
        created_by="reference_import:v0.8",
        mode="vision",
        verification="vision_spot_check_pending",
        placement={"l3_id": "C1.1", "l4_ids": [], "tc": None},
    )


def test_REF09_a_reference_page_check_keeps_the_recorded_state_in_history_and_changes_one_file(
    rig: Rig, tmp_path: Path
) -> None:
    ref = reference(rig)
    evidence = rig.repository.list_units(ref, "evidence_unit")
    rig.repository.replace_units(ref, "evidence_unit", [*evidence, vision_unit()])
    before = digests(tmp_path, ref)
    result = rig.service.check_page(ref, "1A", 4, confirm=True)
    assert result.applied is True and result.units_affected == 1
    unit = rig.repository.get_unit(ref, "evidence_unit", "EU-1A-004-01")
    assert unit.verification == "verified_by_human" and unit.origin == "reference_import"
    (entry,) = unit.history
    assert entry.action == "page_checked" and entry.actor == "local"
    assert entry.before == {"verification": "vision_spot_check_pending"}
    assert entry.after == {"verification": "verified_by_human"}
    assert changed_files(before, digests(tmp_path, ref)) == {"units/evidence_unit.json"}
    untouched = rig.repository.get_unit(ref, "evidence_unit", "EU-1A-001-01")
    assert untouched.history == []


def test_REF09_a_reference_item_edit_keeps_the_recorded_disposition_in_history_and_one_file(
    rig: Rig, tmp_path: Path
) -> None:
    ref = reference(rig)
    before = digests(tmp_path, ref)
    changed = rig.service.edit_item(
        ref, "NS-1", DispositionBody(disposition="Decide", reason="The owner decides")
    )
    assert changed.disposition == "Decide" and changed.original == "Needed"
    unit = rig.repository.get_unit(ref, "open_item", "NS-1")
    assert unit.origin == "reference_import"
    (entry,) = unit.history
    assert entry.action == "edit" and entry.note == "The owner decides"
    assert entry.before == {"disposition": "Needed"}
    assert entry.after == {"disposition": "Decide"}
    assert changed_files(before, digests(tmp_path, ref)) == {"units/open_item.json"}
    other = rig.repository.get_unit(ref, "open_item", "DF-1")
    assert other.history == []
