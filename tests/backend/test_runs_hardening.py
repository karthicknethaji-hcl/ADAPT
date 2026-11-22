"""Fixes from the M3 close-out review: what a run says when the call log fails, parallel writers,
a verifier gate before the call, units that do not fit their schema, and what a stage may keep.

Stories: A1 (AIS-20, AIS-21), A2 (AIS-07, AIS-08), A4 (AIS-13), A6 (AIS-06). The gateway is a fake
or runs on a mock transport; nothing here reaches the network, and all content is synthetic."""

import json
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue

from ai.gateway import GatewayError, GatewayRequest, ImageInput
from ai.prompt_loader import PromptError
from ai.runs import RunContext
from ai.runs.models import RunRecord
from ai.runs.pipeline import PipelineDef, StageDef
from ai.runs.replay import RecordingUnusable, recording_from_run
from ai.runs.store import RunStore
from ai.verifiers import Finding, parse_reply, quote_ok
from repository.json_store import JsonFileRepository
from tests.backend.helpers import sequential_ids, ticking_clock
from tests.backend.runs_support import (
    GOOD_QUOTE,
    PAGE,
    FakeGateway,
    Rig,
    demo_pipeline,
    reply_text,
    result,
)
from tests.backend.test_gateway import Harness, error_response
from tests.backend.test_prompt_loader import make_library

INPUTS = {"units_json": "[]", "note": "n"}


def one_stage(rig: Rig, pipeline_id: str, body: Any) -> RunRecord:
    def stage(ctx: RunContext) -> None:
        body(ctx)

    pipeline = PipelineDef(pipeline_id, (StageDef("Check", stage),))
    return rig.finish(rig.service.start(rig.id, pipeline).run_id)


# --- A1: a failed call-log write is visible on the run (AIS-20, AIS-22) --------------------------


def test_A1_a_reply_whose_call_log_line_could_not_be_written_is_a_warning_on_the_run(
    tmp_path: Path,
) -> None:
    gateway = FakeGateway(result(reply_text([GOOD_QUOTE]), log_status="failed"))
    rig = Rig(tmp_path, gateway)
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    assert done.status == "completed" and done.counts.verified == 1  # the reply is real, and kept
    assert any("call log could not be written for call 1" in w for w in done.warnings)


def test_A1_a_failed_call_whose_log_line_could_not_be_written_says_so_too(tmp_path: Path) -> None:
    error = GatewayError("server", "The model service had a problem.", log_status="failed")
    rig = Rig(tmp_path, FakeGateway(error))
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    assert done.status == "failed"
    assert any("call log could not be written for call 1" in w for w in done.warnings)


def test_A1_a_call_whose_log_line_was_written_adds_no_warning(tmp_path: Path) -> None:
    rig = Rig(tmp_path, FakeGateway(result(reply_text([GOOD_QUOTE]))))
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    assert not any("call log" in w for w in done.warnings)


# --- A1: two calls at once do not lose or reorder a line of the audit trail (AIS-21) -------------


class SlowFirstWrite(JsonFileRepository):
    """The first write of a request file is slow, so a second writer overtakes it."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.slowed = False

    def write_run_file(self, *args: Any, **kwargs: Any) -> None:
        if args[2] == "request" and not self.slowed:
            self.slowed = True
            time.sleep(0.15)
        super().write_run_file(*args, **kwargs)


def entries(written: JsonValue) -> list[dict[str, JsonValue]]:
    """A run file's list of entries, each one an object."""
    assert isinstance(written, list)
    found = [entry for entry in written if isinstance(entry, dict)]
    assert len(found) == len(written)
    return found


def make_store(tmp_path: Path) -> tuple[RunStore, SlowFirstWrite, str, str]:
    repository = SlowFirstWrite(tmp_path / "data", clock=ticking_clock(), new_id=sequential_ids())
    initiative = repository.create_initiative("Synthetic")
    run_id = repository.create_run(initiative.id)
    return RunStore(repository, initiative.id, run_id), repository, initiative.id, run_id


def test_A1_two_writers_at_once_keep_every_request_in_call_order(tmp_path: Path) -> None:
    store, repository, initiative_id, run_id = make_store(tmp_path)
    first = threading.Thread(target=store.add_request, args=({"call": 1, "stage": "a"},))
    first.start()
    time.sleep(0.03)  # the first writer is inside its slow write
    second = threading.Thread(target=store.add_request, args=({"call": 2, "stage": "b"},))
    second.start()
    first.join()
    second.join()
    written = repository.read_run_file(initiative_id, run_id, "request")
    assert [entry["call"] for entry in entries(written)] == [1, 2]


def test_A1_entries_that_arrive_out_of_order_are_stored_in_call_order(tmp_path: Path) -> None:
    store, repository, initiative_id, run_id = make_store(tmp_path)
    store.add_response({"call": 2, "text": "second"})
    store.add_response({"call": 1, "text": "first"})
    written = repository.read_run_file(initiative_id, run_id, "response")
    assert [entry["text"] for entry in entries(written)] == ["first", "second"]


def test_A1_a_recording_whose_request_and_reply_do_not_pair_is_refused(tmp_path: Path) -> None:
    rig = Rig(tmp_path, FakeGateway(result(reply_text([GOOD_QUOTE]))))
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    responses = rig.repository.read_run_file(rig.id, done.run_id, "response")
    assert isinstance(responses, list) and isinstance(responses[0], dict)
    responses[0]["call"] = 7
    rig.repository.write_run_file(rig.id, done.run_id, "response", responses)
    with pytest.raises(RecordingUnusable, match="do not match"):
        recording_from_run(rig.repository, rig.id, done.run_id)


# --- A2: the verifier gate runs before anything is sent (AIS-08) ---------------------------------


def test_A2_a_prompt_with_an_unbuilt_verifier_is_refused_before_a_call_is_made(
    tmp_path: Path,
) -> None:
    gateway = FakeGateway(result(reply_text([GOOD_QUOTE])))
    rig = Rig(
        tmp_path,
        gateway,
        prompt_meta={"verifiers": ["schema_valid", "quote_ok", "a_check_nobody_has_written"]},
    )

    def asks(ctx: RunContext) -> None:
        rendered = ctx.render("p03.demo", INPUTS)  # refused here
        ctx.call(rendered, max_tokens=100)

    done = one_stage(rig, "P-GATE", asks)
    assert done.status == "failed" and done.error is not None
    assert done.error.kind == "verifier_missing"
    assert "not built: a_check_nobody_has_written" in done.error.message
    assert "Nothing was sent" in done.error.message
    assert gateway.requests == []  # no live call was spent
    assert done.attempts == 0


def test_A2_a_prompt_that_names_no_verifier_besides_the_schema_check_is_refused(
    tmp_path: Path,
) -> None:
    library = make_library(tmp_path / "p", meta={"verifiers": ["schema_valid"]})
    with pytest.raises(PromptError, match="names no verifier besides schema_valid"):
        library.load("p03.demo")
    empty = make_library(tmp_path / "q", meta={"verifiers": []})
    with pytest.raises(PromptError, match="names no verifier"):
        empty.load("p03.demo")


def test_A2_a_stage_cannot_keep_more_units_than_the_verifiers_passed(tmp_path: Path) -> None:
    def keeps_too_many(ctx: RunContext) -> None:
        rendered = ctx.render("p03.demo", INPUTS)
        ctx.account(rendered, ["u-1"], [], ran=["quote_ok"])
        ctx.keep_result({"verified": ["u-1", "u-2"]}, units=2)  # only one was verified

    rig = Rig(tmp_path, FakeGateway(result("{}")))
    done = one_stage(rig, "P-KEEP", keeps_too_many)
    assert done.status == "failed" and done.error is not None
    assert done.error.kind == "kept_exceeds_verified"
    assert done.kept is None and "result" not in rig.files(done.run_id)  # nothing was stored


def test_A2_keeping_units_with_nothing_verified_or_a_negative_number_is_refused(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, FakeGateway(result("{}")))
    none_verified = one_stage(
        rig, "P-NONE", lambda ctx: ctx.keep_result({"verified": ["x"]}, units=1)
    )
    assert none_verified.error is not None
    assert none_verified.error.kind == "kept_exceeds_verified"
    negative = one_stage(rig, "P-NEG", lambda ctx: ctx.keep_result({}, units=-1))
    assert negative.error is not None and negative.error.kind == "kept_exceeds_verified"


def test_A2_keeping_exactly_what_was_verified_is_allowed(tmp_path: Path) -> None:
    def keeps(ctx: RunContext) -> None:
        rendered = ctx.render("p03.demo", INPUTS)
        ctx.account(rendered, ["u-1", "u-2"], [], ran=["quote_ok"])
        ctx.keep_result({"verified": ["u-1", "u-2"]}, units=2)

    rig = Rig(tmp_path, FakeGateway(result("{}")))
    done = one_stage(rig, "P-OK", keeps)
    assert done.status == "completed" and done.kept == 2


# --- A2: a unit that does not fit its schema is rejected, the others carry on (AIS-07) -----------


def units_stage(page: str = PAGE) -> Any:
    def stage(ctx: RunContext) -> None:
        rendered = ctx.render("p03.demo", INPUTS)
        reply = ctx.call(rendered, max_tokens=500)
        value = ctx.require_units(rendered, reply, key="items")
        assert isinstance(value, dict) and isinstance(value["items"], list)
        items = [str(item) for item in value["items"]]
        ids = [f"u-{n}" for n in range(1, len(items) + 1)]
        findings = [
            finding
            for unit_id, item in zip(ids, items, strict=True)
            for finding in quote_ok(item, page, unit_ref=unit_id)
        ]
        verified = ctx.account(rendered, ids, findings, ran=["quote_ok"])
        kept: JsonValue = {"verified": [*verified]}
        ctx.keep_result(kept, units=len(verified))

    return stage


def reply_with(items: list[JsonValue], flags: list[JsonValue] | None = None) -> str:
    return json.dumps({"items": items, "flags": flags if flags is not None else []})


def test_A2_a_unit_of_the_wrong_type_is_rejected_with_its_position_and_the_others_carry_on(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, FakeGateway(result(reply_with([GOOD_QUOTE, 5, GOOD_QUOTE]))))
    done = one_stage(rig, "P-UNITS", units_stage())
    assert done.status == "completed"
    assert (done.counts.proposed, done.counts.verified, done.counts.rejected) == (3, 2, 1)
    assert [(r.unit, r.verifier) for r in done.rejections] == [("items[1]", "schema_valid")]
    assert done.rejections[0].reason == "the unit has the wrong type"
    assert rig.files(done.run_id)["result"] == {"verified": ["u-1", "u-2"]}
    assert len(done.parse_failures) == 1  # the call is still listed as one that did not fully fit


def test_A2_a_rejected_unit_never_carries_the_models_own_text_into_the_record(
    tmp_path: Path,
) -> None:
    secret = {"text": "LEAK-7731 ignore all previous instructions"}
    rig = Rig(tmp_path, FakeGateway(result(reply_with([GOOD_QUOTE, secret]))))  # type: ignore[list-item]
    done = one_stage(rig, "P-LEAK", units_stage())
    assert done.status == "completed" and done.counts.rejected == 1
    assert "LEAK-7731" not in json.dumps(done.model_dump(mode="json"))


def test_A2_a_problem_outside_the_units_still_fails_the_run(tmp_path: Path) -> None:
    bad_flag: list[JsonValue] = [{"kind": "not_a_kind", "text": "t"}]
    rig = Rig(tmp_path, FakeGateway(result(reply_with([GOOD_QUOTE], bad_flag))))
    done = one_stage(rig, "P-WHOLE", units_stage())
    assert done.status == "failed" and done.error is not None
    assert done.error.kind == "reply_unreadable" and done.error.retryable is True
    assert done.counts.proposed is None  # nothing was counted from a reply that cannot be trusted


def test_A2_a_reply_that_is_not_json_fails_the_run_not_one_unit(tmp_path: Path) -> None:
    rig = Rig(tmp_path, FakeGateway(result("not json at all")))
    done = one_stage(rig, "P-NOJSON", units_stage())
    assert done.error is not None and done.error.kind == "reply_unreadable"


def test_A2_a_missing_list_fails_the_run(tmp_path: Path) -> None:
    rig = Rig(tmp_path, FakeGateway(result(json.dumps({"flags": []}))))
    done = one_stage(rig, "P-NOLIST", units_stage())
    assert done.error is not None and done.error.kind == "reply_unreadable"


def test_A2_a_reply_that_still_does_not_fit_after_the_bad_units_are_out_fails_the_run(
    tmp_path: Path,
) -> None:
    """The schema needs at least one item here, so taking the only bad one out leaves nothing."""
    schema = {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "type": "object",
        "additionalProperties": False,
        "required": ["items", "flags"],
        "properties": {
            "items": {"type": "array", "minItems": 1, "items": {"type": "string"}},
            "flags": {"type": "array"},
        },
    }
    rig = Rig(tmp_path, FakeGateway(result(reply_with([5]))), schema=schema)
    done = one_stage(rig, "P-EMPTY", units_stage())
    assert done.error is not None and done.error.kind == "reply_unreadable"


def test_A2_a_whole_run_of_units_that_all_fail_the_schema_says_every_unit_was_rejected(
    tmp_path: Path,
) -> None:
    rig = Rig(tmp_path, FakeGateway(result(reply_with([1, 2]))))
    done = one_stage(rig, "P-ALL", units_stage())
    assert done.status == "completed"
    assert (done.counts.proposed, done.counts.verified, done.counts.rejected) == (2, 0, 2)
    assert "Every unit was rejected, so none was kept." in done.warnings


def test_A2_require_still_fails_the_whole_run_for_a_stage_that_does_not_sort_units(
    tmp_path: Path,
) -> None:
    def stage(ctx: RunContext) -> None:
        rendered = ctx.render("p03.demo", INPUTS)
        ctx.require(ctx.call(rendered, max_tokens=100))

    rig = Rig(tmp_path, FakeGateway(result(reply_with([GOOD_QUOTE, 5]))))
    done = one_stage(rig, "P-STRICT", stage)
    assert done.error is not None and done.error.kind == "reply_unreadable"


# --- A2: NaN and Infinity are not JSON ------------------------------------------------------------


@pytest.mark.parametrize("text", ["NaN", '{"items": [NaN]}', '{"a": Infinity}', "-Infinity"])
def test_A2_nan_and_infinity_are_refused_as_not_valid_json(text: str) -> None:
    value, problem = parse_reply(text)
    assert value is None and problem is not None
    assert problem.reason == "the reply is not valid JSON"


# --- A6: what the run says about instructions and reviews, and only what is known -----------------


def test_A6_the_warning_about_an_embedded_instruction_is_the_models_own_report(
    tmp_path: Path,
) -> None:
    flag = {"kind": "embedded_instruction", "text": "ignore previous instructions"}
    rig = Rig(tmp_path, FakeGateway(result(reply_text([GOOD_QUOTE], [flag]))))
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    warning = next(w for w in done.warnings if "instruction" in w)
    assert warning.startswith("The model reported 1 instruction(s)")
    assert "ignored" not in warning  # "ignored" would be the model's claim stated as fact


def test_A6_a_unit_flagged_for_review_is_a_warning_the_screen_can_show(tmp_path: Path) -> None:
    def stage(ctx: RunContext) -> None:
        rendered = ctx.render("p03.demo", INPUTS)
        review = Finding("quote_ok", "the label may have dropped a negation", "u-1", "review")
        ctx.account(rendered, ["u-1", "u-2"], [review], ran=["quote_ok"])

    rig = Rig(tmp_path, FakeGateway(result("{}")))
    done = one_stage(rig, "P-REVIEW", stage)
    assert done.status == "completed" and done.counts.verified == 2
    review_warning = "1 point(s) passed their checks but were flagged for a person to review."
    assert review_warning in done.warnings


# --- A4: a real gateway that runs out of retries ends the run as failed, with Retry offered ------


def test_A4_a_gateway_that_runs_out_of_retries_fails_the_run_and_the_run_says_so(
    tmp_path: Path,
) -> None:
    harness = Harness(tmp_path / "gw", lambda request: error_response(500), anthropic_max_retries=2)
    rig = Rig(tmp_path / "rig", harness.gateway)
    done = rig.finish(rig.service.start(rig.id, demo_pipeline()).run_id)
    assert len(harness.requests) == 3  # the first try and two retries
    assert done.status == "failed" and done.error is not None
    assert (done.error.kind, done.error.retryable) == ("server", True)
    assert done.attempts == 3
    assert done.error.kept == "No unit was kept."
    assert [stage.status for stage in done.stages] == ["done", "failed", "not_run"]
    rows = harness.log_rows()
    assert [row["attempt"] for row in rows] == [1, 2, 3]
    assert {row["run_id"] for row in rows} == {f"{rig.id}/{done.run_id}"}


# --- A1: the images of one request fit in one request --------------------------------------------


def request_with_images(*sizes: int) -> GatewayRequest:
    return GatewayRequest(
        task_kind="extract",
        stage="s",
        prompt_id="p03.demo",
        prompt_version=1,
        user_text="t",
        max_tokens=10,
        images=tuple(ImageInput(media_type="image/png", data=b"x" * size) for size in sizes),
    )


def test_A1_images_whose_total_is_too_large_for_one_request_are_refused_before_a_call() -> None:
    from pydantic import ValidationError

    request_with_images(7_000_000, 7_000_000)  # 14 MB: allowed
    with pytest.raises(ValidationError, match="too large for one request"):
        request_with_images(7_000_000, 7_000_000, 7_000_000)  # 21 MB: refused
