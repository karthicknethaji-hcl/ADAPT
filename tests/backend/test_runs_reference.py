"""Reference runs, runs on the reference initiative, and a run through the real gateway.

Stories: A4 (AIS-14: replay is an explicit choice, never a live call), R4 (spec 10 REF-09: a live
run on the reference data creates run files and never overwrites the loaded data), A1 (AIS-20: the
call log names the run). The recordings are synthetic; nothing here records BASF material."""

import hashlib
import json
from pathlib import Path

import pytest

from ai.runs import (
    ModelGateway,
    RecordedCall,
    Recording,
    RecordingUnusable,
    RunRefused,
    recording_from_run,
)
from tests.backend.helpers import make_unit
from tests.backend.runs_support import (
    GOOD_QUOTE,
    INVENTED_QUOTE,
    OTHER_GOOD_QUOTE,
    FakeGateway,
    NeverCalled,
    Rig,
    demo_pipeline,
    reply_text,
    result,
)
from tests.backend.test_gateway import MODEL, Harness, error_response, ok_response


def a_completed_live_run(rig: Rig) -> str:
    run_id = rig.service.start(rig.id, demo_pipeline()).run_id
    assert rig.finish(run_id).status == "completed"
    return run_id


def tree_hashes(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


# --- A4: a reference run replays recorded replies and never calls the gateway ----------


def test_A4_a_reference_run_replays_a_recording_through_the_same_stages_and_verifiers(
    tmp_path: Path,
) -> None:
    live = FakeGateway(result(reply_text([GOOD_QUOTE, INVENTED_QUOTE, OTHER_GOOD_QUOTE])))
    rig = Rig(tmp_path, live)
    source = a_completed_live_run(rig)
    recording = recording_from_run(rig.repository, rig.id, source)
    calls_before = len(live.requests)

    replay = rig.service.start(rig.id, demo_pipeline(), mode="reference", recording=recording)
    done = rig.finish(replay.run_id)

    assert len(live.requests) == calls_before  # no live call was made
    assert (done.mode, done.status) == ("reference", "completed")
    assert (done.counts.proposed, done.counts.verified, done.counts.rejected) == (3, 2, 1)
    assert [r.unit for r in done.rejections] == ["u-1-2"]  # replay does not skip the verifiers
    assert done.models == [] and done.attempts == 0  # no model is claimed for replayed content
    assert [step.status for step in done.stages] == ["done", "done", "done"]
    response = rig.files(replay.run_id)["response"]
    assert [item["replayed"] for item in response] == [True]
    assert rig.files(replay.run_id)["result"] == rig.files(source)["result"]


def test_A4_a_reference_run_never_gets_the_gateway_at_all(tmp_path: Path) -> None:
    rig = Rig(tmp_path, NeverCalled())
    recording = Recording((RecordedCall("p03.demo", 1, reply_text([GOOD_QUOTE])),))
    done = rig.finish(
        rig.service.start(rig.id, demo_pipeline(), mode="reference", recording=recording).run_id
    )
    assert done.status == "completed" and done.counts.verified == 1


def test_A4_a_reference_run_needs_no_key_and_works_with_live_ai_switched_off(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, None, live_ai_enabled=False)
    recording = Recording((RecordedCall("p03.demo", 1, reply_text([GOOD_QUOTE])),))
    done = rig.finish(
        rig.service.start(rig.id, demo_pipeline(), mode="reference", recording=recording).run_id
    )
    assert done.status == "completed"


def test_A4_a_reference_run_without_a_recording_is_refused_and_creates_nothing(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, NeverCalled())
    with pytest.raises(RunRefused, match="needs a recording"):
        rig.service.start(rig.id, demo_pipeline(), mode="reference")
    assert rig.repository.list_runs(rig.id) == []


def test_A4_a_recording_made_with_another_prompt_version_fails_the_run_instead_of_calling_live(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, NeverCalled())
    recording = Recording((RecordedCall("p03.demo", 2, reply_text([GOOD_QUOTE])),))
    done = rig.finish(
        rig.service.start(rig.id, demo_pipeline(), mode="reference", recording=recording).run_id
    )
    assert done.status == "failed" and done.error is not None
    assert done.error.kind == "recording_mismatch"
    assert "No live call was made in its place" in done.error.message


def test_A4_a_recording_with_fewer_replies_than_the_run_needs_fails_it_and_makes_no_live_call(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, NeverCalled())
    recording = Recording((RecordedCall("p03.demo", 1, reply_text([GOOD_QUOTE])),))
    done = rig.finish(
        rig.service.start(
            rig.id, demo_pipeline(calls=2), mode="reference", recording=recording
        ).run_id
    )
    assert done.error is not None and done.error.kind == "recording_exhausted"
    assert done.counts.verified == 1  # the first reply was replayed and verified before it ran out


def test_A4_replayed_text_that_does_not_fit_the_schema_fails_like_a_live_reply(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, NeverCalled())
    recording = Recording((RecordedCall("p03.demo", 1, "not json"),))
    done = rig.finish(
        rig.service.start(rig.id, demo_pipeline(), mode="reference", recording=recording).run_id
    )
    assert done.error is not None and done.error.kind == "reply_unreadable"


def test_A4_only_a_completed_run_can_be_replayed(tmp_path: Path) -> None:
    from ai.gateway import GatewayError

    rig = Rig(tmp_path, FakeGateway(GatewayError("timeout", "synthetic", retryable=True)))
    failed = rig.service.start(rig.id, demo_pipeline()).run_id
    rig.finish(failed)
    with pytest.raises(RecordingUnusable, match="ended as failed"):
        recording_from_run(rig.repository, rig.id, failed)


def test_A4_a_run_whose_files_do_not_hold_a_whole_set_of_calls_is_not_a_recording(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, FakeGateway(result(reply_text([GOOD_QUOTE]))))
    source = a_completed_live_run(rig)
    rig.repository.write_run_file(rig.id, source, "response", [])
    with pytest.raises(RecordingUnusable, match="no complete set of calls"):
        recording_from_run(rig.repository, rig.id, source)
    rig.repository.write_run_file(rig.id, source, "response", ["text"])
    rig.repository.write_run_file(rig.id, source, "request", ["call"])
    with pytest.raises(RecordingUnusable, match="cannot be read"):
        recording_from_run(rig.repository, rig.id, source)


# --- R4: a live run on the reference initiative ----------


def a_reference_rig(tmp_path: Path, *, live_ai_on_reference_data: bool = True) -> Rig:
    rig = Rig(
        tmp_path,
        FakeGateway(result(reply_text([GOOD_QUOTE, INVENTED_QUOTE]))),
        reference=True,
        live_ai_on_reference_data=live_ai_on_reference_data,
    )
    rig.repository.put_unit(
        rig.id,
        make_unit(
            id="EU-1",
            kind="evidence_unit",
            origin="reference_import",
            basis="Not recorded",
            confidence="Not recorded",
            provenance="Not recorded",
        ),
    )
    rig.repository.write_records(rig.id, "stages", [{"id": "S1", "name": "Loaded stage"}])
    return rig


def test_R4_a_live_run_on_the_reference_data_creates_run_files_and_never_touches_the_loaded_data(
    tmp_path: Path,
) -> None:
    rig = a_reference_rig(tmp_path)
    folder = rig.data_dir / "initiatives" / rig.id
    before = tree_hashes(folder)
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    after = tree_hashes(folder)
    assert done.status == "completed"
    changed = {path for path in after if before.get(path) != after[path]}
    assert changed and all(
        path.startswith("runs/") or path == "initiative.json" for path in changed
    ), changed
    untouched = {path for path in before if path.startswith(("units/", "records/", "uploads/"))}
    assert untouched and all(before[path] == after[path] for path in untouched)


def test_R4_only_the_updated_time_of_the_initiative_changes_not_the_reference_flag_or_name(
    tmp_path: Path,
) -> None:
    rig = a_reference_rig(tmp_path)
    before = rig.repository.get_initiative(rig.id)
    rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    after = rig.repository.get_initiative(rig.id)
    assert (after.reference, after.name, after.owner, after.created_at) == (
        True,
        before.name,
        before.owner,
        before.created_at,
    )
    assert after.updated_at > before.updated_at


def test_R4_the_run_says_live_so_live_content_inside_the_reference_initiative_shows_live(
    tmp_path: Path,
) -> None:
    """M2 change request gap 12: the badge belongs to the content, not to the initiative."""
    rig = a_reference_rig(tmp_path)
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    assert rig.repository.get_initiative(rig.id).reference is True
    assert done.mode == "live"


def test_R4_live_ai_on_the_reference_data_is_a_switch_and_off_means_no_run(
    tmp_path: Path,
) -> None:
    rig = a_reference_rig(tmp_path, live_ai_on_reference_data=False)
    with pytest.raises(RunRefused, match="LIVE_AI_ON_REFERENCE_DATA"):
        rig.service.start(rig.id, demo_pipeline())
    assert rig.repository.list_runs(rig.id) == []
    recording = Recording((RecordedCall("p03.demo", 1, reply_text([GOOD_QUOTE])),))
    replay = rig.service.start(rig.id, demo_pipeline(), mode="reference", recording=recording)
    assert rig.finish(replay.run_id).mode == "reference"  # a replay is not a live call


def test_R4_a_synthetic_initiative_is_not_held_back_by_the_reference_switch(
    tmp_path: Path,
) -> None:
    rig = Rig(
        tmp_path,
        FakeGateway(result(reply_text([GOOD_QUOTE]))),
        live_ai_on_reference_data=False,
    )
    assert rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id).status == "completed"


# --- A1: through the real gateway ----------


def test_A1_a_run_through_the_real_gateway_names_the_run_and_stage_in_every_call_log_line(
    tmp_path: Path,
) -> None:
    replies = iter([error_response(503), ok_response(text=reply_text([GOOD_QUOTE]))])
    harness = Harness(tmp_path / "gw", lambda request: next(replies), anthropic_max_retries=2)
    gateway: ModelGateway = harness.gateway
    rig = Rig(tmp_path, gateway)
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)

    assert done.status == "completed" and done.attempts == 2 and done.models == [MODEL]
    rows = harness.log_rows()
    assert [(r["attempt"], r["status"]) for r in rows] == [(1, "error"), (2, "ok")]
    assert {(r["run_id"], r["stage"], r["unit"]) for r in rows} == {
        (f"{rig.id}/run-0001", "Asking the model", "round-1")
    }
    assert {(r["prompt_id"], r["prompt_version"]) for r in rows} == {("p03.demo", 1)}
    assert "SENTINEL" not in harness.log_text()  # the key never reaches the log


def test_A1_the_prompts_schema_goes_to_the_api_reduced_and_the_full_one_checks_the_reply(
    tmp_path: Path,
) -> None:
    harness = Harness(
        tmp_path / "gw", lambda request: ok_response(text=json.dumps({"items": "wrong"}))
    )
    rig = Rig(tmp_path, harness.gateway)
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    sent = harness.body()["output_config"]["format"]["schema"]
    assert "$schema" not in sent and sent["required"] == ["items", "flags"]
    assert done.status == "failed" and done.error is not None
    assert done.error.kind == "reply_unreadable"  # the API's own check did not decide it


def test_A1_a_failed_call_is_in_the_log_and_the_run_names_it(tmp_path: Path) -> None:
    harness = Harness(tmp_path / "gw", lambda request: error_response(401))
    rig = Rig(tmp_path, harness.gateway)
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    assert done.error is not None and done.error.kind == "authentication"
    assert [r["error_type"] for r in harness.log_rows()] == ["authentication"]


def test_A4_a_run_record_that_cannot_be_read_is_not_a_recording_and_says_so(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, FakeGateway(result(reply_text([GOOD_QUOTE]))))
    source = a_completed_live_run(rig)
    rig.repository.write_run_file(rig.id, source, "run", {"not": "a run record"})
    with pytest.raises(RecordingUnusable, match="cannot be read"):
        recording_from_run(rig.repository, rig.id, source)
