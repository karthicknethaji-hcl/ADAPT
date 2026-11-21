"""Stories: H2 and H6, FND-06 (a count that is not a recorded fact is never 0). The M5 end-to-end
check found "0 recorded" on Home while Assess listed the stored Not Supplied items. The recorded
count of an analysed live initiative includes its stored open items; a live initiative with no
analysis reads "Not recorded"; the reference keeps its own count. Everything is synthetic."""

from pathlib import Path

import pytest

from app.services.initiatives import InitiativeService
from app.services.progress import InitiativeFacts, open_item_count, phase_states
from discover.stores import OpenItemsFile
from tests.backend.test_discover_service import Rig, make_reference, seed_analysis


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path)


def home(rig: Rig) -> InitiativeService:
    return InitiativeService(
        rig.repository,
        computed_open_items=rig.service.computed_open_item_count,
        stored_open_items=rig.service.stored_open_item_count,
    )


def test_H2_an_analysed_live_initiative_counts_its_stored_not_supplied_items_as_recorded(
    rig: Rig,
) -> None:
    rig.add()
    seed_analysis(rig)  # one stored Not Supplied item; one computed item (Outside the Map)
    entry = home(rig).entry(rig.id)
    assert entry.open_items == 1  # the stored item Assess lists, not "0 recorded"
    assert entry.computed_open_items == 1  # the computed count stays apart


def test_H2_a_live_initiative_with_no_analysis_has_no_recorded_count_not_zero(rig: Rig) -> None:
    rig.add()
    entry = home(rig).entry(rig.id)
    assert entry.open_items is None and entry.computed_open_items is None


def test_H2_a_live_initiative_whose_analysis_stored_no_items_has_a_recorded_zero(
    rig: Rig,
) -> None:
    rig.add()
    seed_analysis(rig)
    rig.store.write_open_items(rig.id, OpenItemsFile(items=[]))
    assert home(rig).entry(rig.id).open_items == 0  # the analysis ran and found none: a fact


def test_H6_the_reference_keeps_its_recorded_count_with_the_live_rule_in_place(rig: Rig) -> None:
    reference = make_reference(rig.repository)
    entry = home(rig).entry(reference)
    assert entry.open_items is not None and entry.computed_open_items is None


def test_FND06_the_recorded_count_reads_not_recorded_for_an_unanalysed_live_initiative() -> None:
    facts = InitiativeFacts(has_evidence=True, open_items=0, open_items_unrecorded=True)
    assert open_item_count(facts, phase_states(facts)[1]) is None
    counted = InitiativeFacts(has_evidence=True, open_items=2)
    assert open_item_count(counted, phase_states(counted)[1]) == 2
