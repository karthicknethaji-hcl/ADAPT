"""Stories: DIS-37 and R6 (approving the Process Map baseline: the gate, the version record, the
wording, the frozen state, the next version), D3 (the Process Map read model carries the approval),
S-F6 (a failed write leaves nothing half done) and FND-11 (every edit refused while frozen, with one
sentence). Everything is synthetic; no test here reaches the network."""

import json
from pathlib import Path
from typing import Any

import pytest

from ai.runs import RunRecord
from ai.runs.models import Counts, PromptRef
from discover import approve
from discover.edit_errors import EditConflict
from discover.schemas import AddStepBody, DiscoverState, DispositionBody, StepEditBody
from discover.stores import VERSIONS_FILE
from repository.errors import RecordNotFound, WriteFailed
from tests.backend.discover_edit_support import IMAGE_STEP, analysed, reference
from tests.backend.test_discover_service import Rig

FROZEN_SENTENCE = (
    "Process Map baseline approved. Version 0.1 is frozen. Open version 0.2 to change it."
)
IMAGE_FOOTER = (
    "1 image-read step needs a spot-check before approval. Select a step marked “Review”."
)
FROZEN_LIST = [
    "Sources and page inventory",
    "Evidence units",
    "Stages and lanes",
    "Process steps and flows",
    "Capability links (with the map version used)",
    "Handovers and control points, computed from the above",
]
NOT_BUILT_LIST = ["Roles and RACI", "Map vs Evidence", "Gaps and Questions", "Solution Options"]


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path)


def ready(tmp_path: Path) -> Rig:
    """An analysed rig with a confirmed Frame baseline and the one image-read page checked: every
    gate rule is met."""
    rig = analysed(tmp_path)
    rig.confirm_baseline()
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    return rig


def stored(rig: Rig, initiative_id: str | None = None) -> dict[str, Any]:
    raw = rig.repository.read_records(initiative_id or rig.id, VERSIONS_FILE)
    assert isinstance(raw, dict)
    return dict(raw)


def put_finished_run(rig: Rig, prompt_id: str, status: str = "completed") -> None:
    """A finished analysis run that used one prompt, as the run service records it."""
    run_id = rig.repository.create_run(rig.id)
    record = RunRecord(
        run_id=run_id,
        initiative=rig.id,
        pipeline="P-03",
        mode="live",
        prompts=[
            PromptRef(
                id=prompt_id,
                version=1,
                fragments={},
                profile="default",
                profile_version=1,
                template_hash="x",
            )
        ],
        models=[],
        status=status,
        stages=[],
        counts=Counts(),
        rejections=[],
        reviews=[],
        parse_failures=[],
        flags=[],
        warnings=[],
        error=None,
        attempts=0,
        started_at="2026-11-21T12:00:00.000Z",
        ended_at="2026-11-21T12:05:00.000Z",
        cancel_requested_at=None,
        request_ref="request",
        response_ref="response",
        result_ref=None,
    )
    rig.repository.write_run_file(rig.id, run_id, "run", record.model_dump(mode="json"))
    rig.store.record_run(rig.id, run_id)


# --- the gate (DIS-37) ----------------------------------------------------------------------------


def test_DIS37_nothing_to_approve_before_the_analysis_and_the_state_says_why(rig: Rig) -> None:
    rig.add()
    rig.confirm_baseline()
    state = rig.state()
    assert state.can_approve is False
    assert state.approval_blockers.other == approve.NO_MAP
    assert state.approval_blockers.unchecked_image_steps == 0
    assert state.approval.approved is False and state.approval.footer is None
    with pytest.raises(approve.ApprovalRefused, match="no process map to approve"):
        rig.service.approve_baseline(rig.id)
    assert rig.state().approval.versions == []


def test_DIS37_a_map_with_no_step_that_is_not_rejected_cannot_be_approved(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    for step_id in ("ST-01", "ST-02", "ST-03"):  # ST-04 was rejected by a verifier already
        rig.service.review_step(rig.id, step_id, "reject", None)
    state = rig.state()
    assert state.approval_blockers.other == approve.NO_STEPS and state.can_approve is False
    with pytest.raises(approve.ApprovalRefused) as refused:
        rig.service.approve_baseline(rig.id)
    assert str(refused.value) == approve.NO_STEPS


def test_DIS37_an_unchecked_image_read_step_blocks_approval_and_is_counted(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    rig.confirm_baseline()
    state = rig.state()
    assert state.approval_blockers.unchecked_image_steps == 1
    assert state.approval_blockers.other is None
    assert state.approval_blockers.footer == IMAGE_FOOTER
    assert state.can_approve is False
    with pytest.raises(approve.ApprovalRefused) as refused:
        rig.service.approve_baseline(rig.id)
    assert str(refused.value) == IMAGE_FOOTER
    assert rig.state().approval.versions == []
    # Marking the page as checked clears the step; accepting the step alone would not.
    rig.service.review_step(rig.id, IMAGE_STEP, "accept", None)
    assert rig.state().approval_blockers.unchecked_image_steps == 1
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    cleared = rig.state()
    assert cleared.approval_blockers.unchecked_image_steps == 0 and cleared.can_approve is True
    assert cleared.approval_blockers.footer is None


def test_DIS37_the_footer_counts_in_the_plural_and_names_the_review_marker() -> None:
    assert approve.image_steps_text(2) == (
        "2 image-read steps need a spot-check before approval. Select a step marked “Review”."
    )
    assert "To check" not in approve.image_steps_text(2)


def test_DIS37_an_active_run_blocks_approval(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = ready(tmp_path)
    monkeypatch.setattr(rig.runs, "has_active_run", lambda _id: True)
    assert rig.state().approval_blockers.other == approve.RUN_ACTIVE
    with pytest.raises(approve.ApprovalRefused) as refused:
        rig.service.approve_baseline(rig.id)
    assert str(refused.value) == approve.RUN_ACTIVE
    monkeypatch.undo()
    assert rig.state().approval.versions == []


def test_DIS37_no_confirmed_frame_baseline_blocks_approval(tmp_path: Path) -> None:
    rig = analysed(tmp_path)  # the linking ran, but Frame confirmed nothing
    rig.service.check_page(rig.id, "S1", 1, confirm=True)
    assert rig.state().approval_blockers.other == approve.NO_BASELINE
    with pytest.raises(approve.ApprovalRefused) as refused:
        rig.service.approve_baseline(rig.id)
    assert str(refused.value) == approve.NO_BASELINE
    assert rig.state().approval.approved is False


def test_DIS37_a_refusal_changes_nothing(tmp_path: Path) -> None:
    rig = analysed(tmp_path)
    before = rig.repository.change_marker(rig.id)
    with pytest.raises(approve.ApprovalRefused):
        rig.service.approve_baseline(rig.id)
    assert rig.repository.change_marker(rig.id) == before


# --- the version record (R6) ----------------------------------------------------------------------


def test_R6_approving_writes_one_version_record_with_every_field(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    put_finished_run(rig, "p03.extract_steps")
    state = rig.service.approve_baseline(rig.id)
    file = stored(rig)
    assert set(file) == {"schema_version", "versions", "draft"} and file["draft"] is None
    (record,) = file["versions"]
    pages = state.totals.pages
    assert record["version"] == "0.1" and record["status"] == "approved"
    assert record["confirmed_by"] == "local" and record["mode"] == "live"
    assert record["date"] == record["confirmed_at"][:10]
    assert record["map_version"] == "0.1" and record["sources_used"] == ["S1"]
    assert record["counts"] == {
        "sources": 1,
        "pages": pages,
        "units": 3,
        "steps": 3,  # ST-04 was rejected by a verifier
        "flows": 3,
        "stages": 2,  # the third stage was rejected by a verifier
        "lanes": 2,
    }
    assert record["frozen"] == FROZEN_LIST
    assert record["not_built"] == NOT_BUILT_LIST
    assert "label_is_substring_of_cited_unit" in record["checks_run"]
    assert "Not recorded" not in record["checks_run"]
    assert set(record) == {
        "version",
        "date",
        "status",
        "confirmed_by",
        "confirmed_at",
        "mode",
        "map_version",
        "sources_used",
        "counts",
        "frozen",
        "not_built",
        "checks_run",
    }
    assert state.approval.versions[0].version == "0.1"


def test_R6_a_blank_in_the_record_says_not_recorded_and_is_never_zero(tmp_path: Path) -> None:
    rig = ready(tmp_path)  # no analysis run with prompts is on record
    rig.service.approve_baseline(rig.id)
    (record,) = stored(rig)["versions"]
    assert record["checks_run"] == ["Not recorded"]
    # A reference initiative has no page counts: written "Not recorded".
    ref = reference(rig)
    rig.service.approve_baseline(ref)
    (ref_record,) = stored(rig, ref)["versions"]
    assert ref_record["counts"]["pages"] == "Not recorded"


def test_R6_the_checks_run_name_the_verifiers_of_the_finished_runs_only(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    put_finished_run(rig, "p03.extract_steps")
    # An earlier run of p07 failed. Approval is allowed here only because the stored state says the
    # open items were found by a later run (a Retry): a failed run alone never opens the gate (it
    # needs every stage complete, M5 review finding 1), and its checks are not counted as run.
    put_finished_run(rig, "p07.derive_open_items", status="failed")
    rig.service.approve_baseline(rig.id)
    (record,) = stored(rig)["versions"]
    assert "label_is_substring_of_cited_unit" in record["checks_run"]
    assert "not_supplied_is_not_a_source" not in record["checks_run"]  # the failed run's prompt


def test_R6_the_state_after_approval_has_the_wording_and_the_approval_object(
    tmp_path: Path,
) -> None:
    rig = ready(tmp_path)
    state = rig.service.approve_baseline(rig.id)
    assert state.phase.chip == "Process Map approved, Version 0.1"
    assert state.phase.approved is True and state.phase.version == "0.1"
    assert [step.state for step in state.phase.steps] == ["done"] * 4
    approval = state.approval
    assert approval.approved is True and approval.draft is False and approval.version == "0.1"
    assert approval.date is not None and approval.date == approval.versions[0].date
    assert approval.frozen == FROZEN_LIST and approval.not_built == NOT_BUILT_LIST
    assert approval.not_built_text == "not built in this version"
    assert approval.footer == "Process Map baseline approved. Version 0.1 is frozen."
    assert state.can_approve is False
    assert state.approval_blockers.unchecked_image_steps == 0
    assert state.approval_blockers.other is None
    assert state.screen == "process_map" and state.badge is None


def test_R6_before_approval_the_chip_says_in_progress_and_the_date_is_not_recorded(
    tmp_path: Path,
) -> None:
    state = ready(tmp_path).state()
    assert state.phase.chip == "In Progress" and state.phase.approved is False
    assert state.approval.date is None and state.approval.footer is None
    assert state.approval.version == "0.1" and state.can_approve is True


def test_R6_an_approved_baseline_cannot_be_approved_again(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    rig.service.approve_baseline(rig.id)
    with pytest.raises(approve.ApprovalRefused) as refused:
        rig.service.approve_baseline(rig.id)
    assert str(refused.value) == approve.ALREADY_APPROVED
    assert len(stored(rig)["versions"]) == 1


# --- frozen: every edit is refused with one sentence (FND-11) -------------------------------------


def edit_calls(rig: Rig) -> list[Any]:
    """Every way to change the Process Map, as calls that would succeed on an editable map."""
    service, rid = rig.service, rig.id
    return [
        lambda: service.review_step(rid, "ST-01", "accept", None),
        lambda: service.edit_step(rid, "ST-01", StepEditBody(label="Changed", reason="Typo")),
        lambda: service.comment_step(rid, "ST-01", "A note"),
        lambda: service.add_step(
            rid,
            AddStepBody(label="New", lane="LN-01", stage="STG-01", reason="Not in the documents"),
        ),
        lambda: service.connect_steps(rid, "ST-01", "ST-03"),
        lambda: service.disconnect_steps(rid, "ST-01", "ST-02", "Not in the procedure"),
        lambda: service.check_page(rid, "S1", 1, confirm=True),
        lambda: service.edit_item(
            rid, "NS-01", DispositionBody(disposition="Decide", reason="Ask the owner")
        ),
        lambda: service.add_source(rid, "more.pdf", b"%PDF-1.4"),
        lambda: service.set_role(rid, "S1", "Reference"),
        lambda: service.acknowledge_unread(rid),
        lambda: service.start_analysis(rid),
        lambda: service.retry(rid),
    ]


def test_FND11_once_approved_every_edit_is_refused_with_the_one_sentence(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    rig.service.approve_baseline(rig.id)
    before = rig.repository.change_marker(rig.id)
    for call in edit_calls(rig):
        with pytest.raises(EditConflict) as refused:
            call()
        assert str(refused.value) == FROZEN_SENTENCE
    assert rig.repository.change_marker(rig.id) == before


def test_FND11_counting_a_page_check_is_still_allowed_while_frozen_because_it_changes_nothing(
    tmp_path: Path,
) -> None:
    rig = ready(tmp_path)
    rig.service.approve_baseline(rig.id)
    result = rig.service.check_page(rig.id, "S1", 1, confirm=False)
    assert result.applied is False


def test_FND11_reading_the_details_and_the_state_still_works_while_frozen(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    rig.service.approve_baseline(rig.id)
    assert rig.service.step_details(rig.id, "ST-01").id == "ST-01"
    assert rig.state().findings is not None


def test_R6_the_frozen_sentence_follows_the_version() -> None:
    from discover.stores import DiscoverVersionRecord, VersionCounts, VersionsFile

    def record(label: str) -> DiscoverVersionRecord:
        return DiscoverVersionRecord(
            version=label,
            date="2026-11-21",
            confirmed_by="local",
            confirmed_at="2026-11-21T12:00:00.000Z",
            mode="live",
            map_version="0.1",
            sources_used=[],
            counts=VersionCounts(sources=0, pages=0, units=0, steps=0, flows=0, stages=0, lanes=0),
            frozen=[],
            not_built=[],
            checks_run=[],
        )

    file = VersionsFile(versions=[record("0.1"), record("0.2")])
    assert approve.frozen_sentence(file) == (
        "Process Map baseline approved. Version 0.2 is frozen. Open version 0.3 to change it."
    )
    assert approve.next_label(file) == "0.3" and approve.next_label(VersionsFile()) == "0.1"


# --- the next version (FRM-19) --------------------------------------------------------------------


def test_R6_a_version_cannot_be_opened_before_an_approval(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    with pytest.raises(approve.ApprovalRefused) as refused:
        rig.service.open_next_version(rig.id)
    assert str(refused.value) == approve.NOT_APPROVED
    with pytest.raises(RecordNotFound):
        rig.repository.read_records(rig.id, VERSIONS_FILE)


def test_R6_opening_version_0_2_makes_a_draft_and_unfreezes_edits(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    rig.service.approve_baseline(rig.id)
    state = rig.service.open_next_version(rig.id)
    assert state.phase.chip == "Version 0.2, Draft" and state.phase.approved is False
    assert state.phase.version == "0.2"
    approval = state.approval
    assert (approval.version, approval.approved, approval.draft) == ("0.2", False, True)
    assert approval.date is None
    assert approval.footer == "Version 0.2 is a draft. Version 0.1 stays as it was approved."
    assert [v.version for v in approval.versions] == ["0.1"]  # the earlier record stays
    assert [step.state for step in state.phase.steps] == ["done", "done", "current", "todo"]
    commented = rig.service.comment_step(rig.id, "ST-01", "An edit in the draft")
    assert commented.comments[-1].text == "An edit in the draft"
    with pytest.raises(approve.ApprovalRefused, match="already open as a draft"):
        rig.service.open_next_version(rig.id)


def test_R6_approving_again_writes_0_2_and_keeps_0_1(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    rig.service.approve_baseline(rig.id)
    first = stored(rig)["versions"][0]
    rig.service.open_next_version(rig.id)
    rig.service.review_step(rig.id, "ST-01", "accept", None)
    state = rig.service.approve_baseline(rig.id)
    file = stored(rig)
    assert [v["version"] for v in file["versions"]] == ["0.1", "0.2"]
    assert file["versions"][0] == first and file["draft"] is None
    assert state.phase.chip == "Process Map approved, Version 0.2"
    assert state.approval.version == "0.2" and state.approval.approved is True
    assert state.approval.footer == "Process Map baseline approved. Version 0.2 is frozen."
    with pytest.raises(EditConflict) as refused:
        rig.service.comment_step(rig.id, "ST-01", "x")
    assert str(refused.value) == (
        "Process Map baseline approved. Version 0.2 is frozen. Open version 0.3 to change it."
    )


def test_R6_the_draft_must_meet_the_gate_again(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    rig.service.approve_baseline(rig.id)
    rig.service.open_next_version(rig.id)
    rig.service.review_step(rig.id, "ST-01", "reject", None)
    rig.service.review_step(rig.id, "ST-02", "reject", None)
    rig.service.review_step(rig.id, "ST-03", "reject", None)
    with pytest.raises(approve.ApprovalRefused) as refused:
        rig.service.approve_baseline(rig.id)
    assert str(refused.value) == approve.NO_STEPS
    assert [v["version"] for v in stored(rig)["versions"]] == ["0.1"]


# --- atomic (S-F6) --------------------------------------------------------------------------------


def failing_versions_write(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    real = rig.repository.write_records

    def failing(initiative_id: str, name: str, data: Any) -> None:
        if name == VERSIONS_FILE:
            raise WriteFailed("records/discover_versions.json", "disk full", retryable=True)
        real(initiative_id, name, data)

    monkeypatch.setattr(rig.repository, "write_records", failing)


def test_S_F6_a_failed_write_leaves_no_record_and_the_baseline_editable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = ready(tmp_path)
    failing_versions_write(rig, monkeypatch)
    with pytest.raises(WriteFailed):
        rig.service.approve_baseline(rig.id)
    monkeypatch.undo()
    state = rig.state()
    assert state.approval.versions == [] and state.approval.approved is False
    assert state.phase.chip == "In Progress"
    with pytest.raises(RecordNotFound):  # the file was never written
        rig.repository.read_records(rig.id, VERSIONS_FILE)
    rig.service.comment_step(rig.id, "ST-01", "still editable")
    assert rig.service.approve_baseline(rig.id).approval.approved is True  # and a retry converges


def test_S_F6_a_failed_write_when_opening_a_version_keeps_the_baseline_frozen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = ready(tmp_path)
    rig.service.approve_baseline(rig.id)
    before = stored(rig)
    failing_versions_write(rig, monkeypatch)
    with pytest.raises(WriteFailed):
        rig.service.open_next_version(rig.id)
    monkeypatch.undo()
    assert stored(rig) == before
    assert rig.state().approval.approved is True


# --- the words (R6) -------------------------------------------------------------------------------


def versions_text(rig: Rig) -> str:
    try:
        return json.dumps(rig.repository.read_records(rig.id, VERSIONS_FILE))
    except RecordNotFound:
        return ""


def test_R6_the_words_discover_is_approved_appear_nowhere(tmp_path: Path) -> None:
    rig = ready(tmp_path)
    texts: list[str] = []

    def collect() -> None:
        texts.append(json.dumps(rig.state().model_dump(mode="json")))
        texts.append(versions_text(rig))

    collect()
    rig.service.approve_baseline(rig.id)
    collect()
    for call in edit_calls(rig):
        try:
            call()
        except EditConflict as error:
            texts.append(str(error))
    with pytest.raises(approve.ApprovalRefused) as again:
        rig.service.approve_baseline(rig.id)
    texts.append(str(again.value))
    rig.service.open_next_version(rig.id)
    collect()
    assert any("Process Map baseline approved" in text for text in texts)  # the test saw the words
    for text in texts:
        assert "discover is approved" not in text.lower()
        assert "discover approved" not in text.lower()


# --- the reference initiative (R6, REF-09) --------------------------------------------------------


def test_R6_the_reference_initiative_can_be_approved_on_its_supplied_map(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    ref = reference(rig)
    state = rig.service.state(ref)
    assert state.can_approve is True and state.badge == "reference"
    after = rig.service.approve_baseline(ref)
    (record,) = stored(rig, ref)["versions"]
    assert record["mode"] == "reference" and record["version"] == "0.1"
    assert record["map_version"] == "supplied" and record["sources_used"] == ["1A", "CS"]
    assert record["counts"]["pages"] == "Not recorded" and record["counts"]["sources"] == 2
    assert record["counts"]["steps"] == 2 and record["counts"]["units"] == 1
    assert record["checks_run"] == ["Not recorded"]
    assert record["frozen"] == FROZEN_LIST and record["not_built"] == NOT_BUILT_LIST
    assert after.badge == "reference" and after.phase.chip == "Process Map approved, Version 0.1"
    with pytest.raises(EditConflict) as refused:
        rig.service.review_step(ref, "CW-01", "accept", None)
    assert str(refused.value) == FROZEN_SENTENCE


def test_R6_the_reference_initiative_is_not_changed_by_approving_it(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    ref = reference(rig)
    steps = rig.repository.list_units(ref, "process_step")
    rig.service.approve_baseline(ref)
    assert rig.repository.list_units(ref, "process_step") == steps


def test_D3_the_state_of_an_unanalysed_initiative_carries_an_approval_that_says_nothing_yet(
    rig: Rig,
) -> None:
    state: DiscoverState = rig.state()
    assert state.approval.approved is False and state.approval.draft is False
    assert state.approval.versions == [] and state.approval.version == "0.1"
    assert state.approval.frozen == FROZEN_LIST
    assert state.can_approve is False and state.approval_blockers.other == approve.NO_MAP
