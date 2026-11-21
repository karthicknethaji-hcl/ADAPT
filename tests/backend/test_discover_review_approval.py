"""Stories: DIS-37 and R6 (M5 review, finding 1): the Process Map baseline cannot be approved while
the analysis of a live initiative has not finished every stage, the version record says what it
really froze, and a live approval records the map version. Everything is synthetic; no test here
reaches the network."""

from pathlib import Path

import pytest

from discover import approve
from tests.backend.test_discover_approve import ready, stored
from tests.backend.test_discover_service import Rig, seed_analysis


def unfinished(tmp_path: Path, completed: tuple[str, ...]) -> Rig:
    rig = Rig(tmp_path)
    rig.add()
    seed_analysis(rig, completed=completed)  # type: ignore[arg-type]
    rig.confirm_baseline()
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    return rig


@pytest.mark.parametrize(
    ("completed", "words"),
    [
        (("assembled",), "the links to the capability map and the open items are missing"),
        (("assembled", "linked"), "the open items is missing"),
        (("assembled", "items"), "the links to the capability map is missing"),
    ],
)
def test_DIS37_an_analysis_that_did_not_finish_every_stage_cannot_be_approved(
    tmp_path: Path, completed: tuple[str, ...], words: str
) -> None:
    rig = unfinished(tmp_path, completed)
    state = rig.state()
    assert state.can_approve is False
    assert state.approval_blockers.other is not None
    assert state.approval_blockers.other.startswith("The analysis did not finish: ")
    assert "Run Retry first." in state.approval_blockers.other
    before = rig.repository.change_marker(rig.id)
    with pytest.raises(approve.ApprovalRefused) as refused:
        rig.service.approve_baseline(rig.id)
    assert str(refused.value) == state.approval_blockers.other
    assert rig.repository.change_marker(rig.id) == before
    assert rig.state().approval.versions == []


def test_DIS37_the_refusal_names_what_is_missing_in_plain_words() -> None:
    assert approve.incomplete_text(["linked", "items"]) == (
        "The analysis did not finish: the links to the capability map and the open items are "
        "missing. Run Retry first. Nothing was changed."
    )
    assert approve.incomplete_text(["items"]).startswith(
        "The analysis did not finish: the open items is missing."
    )


def test_DIS37_with_every_stage_finished_the_record_freezes_everything_and_notes_the_map_version(
    tmp_path: Path,
) -> None:
    rig = ready(tmp_path)
    rig.service.approve_baseline(rig.id)
    (record,) = stored(rig)["versions"]
    assert record["map_version"] == "0.1" and record["map_version"] != "Not recorded"
    assert record["frozen"] == list(approve.FROZEN)
    assert record["not_built"] == list(approve.NOT_BUILT)


def test_DIS37_a_live_approval_without_a_recorded_link_version_is_refused(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    rig.store.update_state(rig.id, lambda s: s.model_copy(update={"map_version": None}))
    state = rig.state()
    assert state.can_approve is False
    assert state.approval_blockers.other is not None
    assert "the links to the capability map" in state.approval_blockers.other


def test_R6_the_record_is_built_from_the_stages_that_really_completed() -> None:
    frozen, not_built = approve.frozen_and_not_built(["assembled"])
    assert approve.FROZEN[4] not in frozen
    assert f"{approve.FROZEN[4]}: not built in this version" in not_built
    assert f"{approve.OPEN_ITEMS_PART}: not built in this version" in not_built
    assert not_built[:4] == list(approve.NOT_BUILT)
    assert approve.FROZEN[3] in frozen
    # Nothing built at all: only what needs no stage is frozen.
    only, _ = approve.frozen_and_not_built([])
    assert only == [approve.FROZEN[0]]
    # The reference initiative's loaded data stands in for the stages.
    full, built = approve.frozen_and_not_built(None)
    assert full == list(approve.FROZEN) and built == list(approve.NOT_BUILT)


def test_R6_build_record_uses_the_completed_stages_and_the_default_is_the_full_record() -> None:
    from discover.stores import VersionCounts, VersionsFile

    counts = VersionCounts(
        sources=1, pages=1, units=1, steps=1, flows=1, stages=1, lanes=1
    )
    common = {
        "at": "2026-11-22T10:00:00.000Z",
        "mode": "live",
        "map_version": "0.1",
        "sources_used": ["S1"],
        "counts": counts,
        "checks_run": [],
    }
    partial = approve.build_record(VersionsFile(), completed=["assembled"], **common)  # type: ignore[arg-type]
    assert approve.FROZEN[4] not in partial.frozen
    assert any(text.endswith("not built in this version") for text in partial.not_built[4:])
    full = approve.build_record(VersionsFile(), **common)  # type: ignore[arg-type]
    assert full.frozen == list(approve.FROZEN)
