"""What a stage of a pipeline can do (spec 02 AIS-05 to AIS-14).

A pipeline is a list of named stages (pipeline.py). A stage is a function that receives a
RunContext. Through it a stage renders a prompt, calls the model, has the reply checked against the
prompt's full schema, hands its units to be counted against the verifiers' findings, and keeps its
verified result. Everything the product claims about a run is done here, in one place, so a module
configures a pipeline and writes no call code (spec 02 section 1).

- The model proposes, scripts verify. `account` counts a unit as verified only when no verifier
  rejected it. Counts are computed here, never read from a model reply (AIS-08).
- A reply that is not JSON, or does not fit its schema, is a parse failure. It is recorded with the
  rule and the position, and never repaired (AIS-07, section 4.6).
- A Cancel is heard at every checkpoint: before a stage, before a call, and after a call returns
  (a call already on its way cannot be recalled). A reply that arrives after Cancel is stored, so
  the cost is on the log, and its units are not verified or kept.
- A reference run replays recorded replies in order and never calls the gateway. If the recording
  does not fit, the run fails; it does not fall back to a live call (AIS-14).
"""

import hashlib
import re
import threading
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Protocol

from pydantic import JsonValue, ValidationError

from ai.call_log import NOT_RECORDED
from ai.gateway import (
    Effort,
    GatewayError,
    GatewayRequest,
    GatewayResult,
    ImageInput,
)
from ai.prompt_loader import Profile, PromptError, PromptLibrary, RenderedPrompt
from ai.runs.models import (
    MAX_FLAG_TEXT,
    Counts,
    ParseFailure,
    PromptRef,
    Rejection,
    ReviewFlag,
    RunCancelled,
    RunError,
    RunFailed,
    RunFlag,
    RunMode,
    RunRecord,
    Stage,
    StageStatus,
)
from ai.runs.store import RunStore, file_ref
from ai.verifier_registry import BUILT
from ai.verifiers import Finding, parse_reply, schema_valid
from repository.clock import Clock

MAX_PARSE_REASON: Final = 400
# A verifier's reason can carry an id the model supplied, so it is cut before it is stored.
MAX_REASON: Final = 300
SHOWN_SCHEMA_PROBLEMS: Final = 3


class ModelGateway(Protocol):
    """What a run needs from the gateway. The real Gateway satisfies it; a test passes a fake."""

    def complete(
        self,
        request: GatewayRequest,
        *,
        run_id: str | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> GatewayResult: ...


@dataclass(frozen=True)
class RecordedCall:
    """One reply of an earlier run, kept to be replayed (spec 02 section 4.4)."""

    prompt_id: str
    prompt_version: int
    text: str
    model: str = NOT_RECORDED


@dataclass(frozen=True)
class Recording:
    calls: tuple[RecordedCall, ...]


@dataclass(frozen=True)
class ParsedReply:
    """A reply after it was parsed and checked against the prompt's schema."""

    call: int
    text: str
    #: The reply as JSON when it parsed and fits its schema, else None.
    value: JsonValue | None
    #: Why it does not, in rules and positions. Empty when the reply is usable.
    findings: list[Finding]
    #: The reply as JSON when it parsed at all, even if it does not fit its schema. Only
    #: `require_units` reads it, to take out the units that do not fit.
    raw: JsonValue | None = None

    @property
    def usable(self) -> bool:
        return self.value is not None and not self.findings


class RunContext:
    def __init__(
        self,
        *,
        record: RunRecord,
        store: RunStore,
        library: PromptLibrary,
        gateway: ModelGateway | None,
        recording: Recording | None,
        cancel: threading.Event,
        profile: Profile | None,
        clock: Clock,
    ) -> None:
        self._record = record
        self._store = store
        self._library = library
        self._gateway = gateway
        self._recording = recording
        self._cancel = cancel
        self._profile = profile
        self._clock = clock
        self._lock = threading.RLock()
        self._calls = 0
        # Set when the run's final record is written. A worker thread that finishes after that
        # (a call already on its way when the run ended) can change nothing in the record and
        # cannot start another call (performance work, 23 Nov 2026).
        self._closed = False
        self.stage_name = ""

    # --- the record ---------------------------------------------------------------------------

    @property
    def initiative_id(self) -> str:
        return self._record.initiative

    @property
    def run_id(self) -> str:
        return self._record.run_id

    @property
    def mode(self) -> RunMode:
        return self._record.mode

    def snapshot(self) -> RunRecord:
        with self._lock:
            return self._record

    def _update(self, **changes: object) -> RunRecord:
        """Change the record, write it, and tell the service. Raises a RepositoryError if the
        record cannot be written."""
        # Written inside the lock, so two changes (a stage finishing, a Cancel) reach the disk and
        # the service in the order they were made, and the file never holds the older one.
        with self._lock:
            if self._closed:
                return self._record  # the run has ended: a late worker changes nothing
            self._record = self._record.model_copy(update=changes)
            record = self._record
            self._store.save_record(record)
        return record

    def set_stage(self, index: int, status: StageStatus) -> None:
        with self._lock:
            stages = [
                stage.model_copy(update={"status": status}) if i == index else stage
                for i, stage in enumerate(self._record.stages)
            ]
        self._update(stages=stages)

    # --- cancel -------------------------------------------------------------------------------

    def request_cancel(self) -> RunRecord:
        """Called by the service when the user chooses Cancel. The run stops at its next
        checkpoint."""
        with self._lock:
            already = self._cancel.is_set()
            self._cancel.set()
            if already or self._record.status != "running":
                return self._record
            return self._update(status="cancelling", cancel_requested_at=self._clock())

    @property
    def cancel_requested(self) -> bool:
        return self._cancel.is_set()

    def checkpoint(self) -> None:
        """A safe point. Raises RunCancelled if the user asked to Cancel."""
        if self._cancel.is_set() or self._closed:
            raise RunCancelled

    # --- prompts and calls --------------------------------------------------------------------

    def declares_input(self, prompt_id: str, name: str, *, version: int | None = None) -> bool:
        """True when the active (or named) version of the prompt places the input `name`. A caller
        that has an optional input offers it only to a prompt that takes it, because the loader
        refuses an input the prompt does not declare. A prompt that cannot be loaded says False;
        `render` then fails with the real reason."""
        try:
            prompt = self._library.load(prompt_id, version)
        except PromptError:
            return False
        return name in prompt.inputs and name not in prompt.unused_inputs

    def render(
        self, prompt_id: str, inputs: Mapping[str, str], *, version: int | None = None
    ) -> RenderedPrompt:
        """The prompt with its inputs in place. Raises RunFailed if it cannot be built, so a
        missing input or a document holding a closing tag stops the run before anything is sent."""
        try:
            prompt = self._library.load(prompt_id, version)
            rendered = self._library.render(prompt, inputs, self._profile)
        except PromptError as error:
            raise RunFailed("prompt", f"{error} Nothing was sent.") from None
        unbuilt = [name for name in rendered.verifiers if name not in BUILT]
        if unbuilt:
            # Found here, not after the call: a prompt that cannot be verified must not spend a
            # live call first (AIS-08, non-negotiable 3). It is a gap, not a pass.
            raise RunFailed(
                "verifier_missing",
                f"The prompt {rendered.prompt_id} needs verifiers that are not built "
                f"(not built: {', '.join(unbuilt)}), so it cannot run to a verified result. "
                "Nothing was sent.",
            )
        ref = PromptRef(
            id=rendered.prompt_id,
            version=rendered.version,
            fragments=rendered.fragments,
            profile=rendered.profile.name,
            profile_version=rendered.profile.version,
            template_hash=rendered.template_hash,
        )
        with self._lock:
            if ref not in self._record.prompts:
                self._update(prompts=[*self._record.prompts, ref])
        return rendered

    def call(
        self,
        rendered: RenderedPrompt,
        *,
        max_tokens: int,
        unit: str | None = None,
        effort: Effort | None = None,
        system: str | None = None,
        images: Sequence[ImageInput] = (),
    ) -> ParsedReply:
        """Send the prompt (or replay its recorded reply), store both, parse the reply and check it
        against the prompt's full schema. Raises RunCancelled or RunFailed; a reply that does not
        fit is returned with its findings and is also listed as a parse failure."""
        self.checkpoint()
        with self._lock:
            self._calls += 1
            number = self._calls
        self._store.add_request(
            self._request_item(rendered, number, unit, max_tokens, effort, system, images)
        )
        if self.mode == "reference":
            text = self._replay(rendered, number)
        else:
            text = self._send(rendered, number, unit, max_tokens, effort, system, images)
        self.checkpoint()  # a reply that came after Cancel is stored, and nothing more is done
        return self._parse(rendered, number, text)

    def require(self, reply: ParsedReply) -> JsonValue:
        """The reply's value, or end the run. A reply that is not JSON or does not fit its schema
        gives nothing to verify, and it is not repaired (AIS-07, section 4.6); the run fails with
        Retry offered, because another reply may fit."""
        if reply.value is None or reply.findings:
            raise RunFailed(
                "reply_unreadable",
                "The model's reply did not fit the expected form, so nothing from it was kept. "
                "Retrying may give a usable reply.",
                retryable=True,
            )
        return reply.value

    def require_units(self, rendered: RenderedPrompt, reply: ParsedReply, *, key: str) -> JsonValue:
        """Like `require`, for a reply whose units are the items of the list under `key`. A unit
        that does not fit its schema is rejected with the rule and its position, and the others
        carry on (spec 02 section 4.6: "mark those units failed with the reason"; AIS-07). It is
        not repaired: the unit is taken out whole.

        The run still fails, as `require` does, when the reply is not JSON, when a problem is not
        inside one unit (a missing field of the reply itself, say), or when the reply still does
        not fit once the units that did not fit are out."""
        if reply.value is not None and not reply.findings:
            return reply.value
        misfits = self._misfits(reply, key)
        raw = reply.raw
        if misfits is None or not isinstance(raw, dict) or not isinstance(raw.get(key), list):
            return self.require(reply)
        items = raw[key]
        assert isinstance(items, list)
        fitted: JsonValue = {
            **raw,
            key: [item for index, item in enumerate(items) if index not in misfits],
        }
        if schema_valid(fitted, rendered.schema):
            return self.require(reply)
        rejections = [
            Rejection(
                unit=f"{key}[{index}]",
                verifier="schema_valid",
                reason="; ".join(reasons)[:MAX_REASON],
            )
            for index, reasons in sorted(misfits.items())
        ]
        with self._lock:
            before = self._record.counts
            self._update(
                counts=Counts(
                    proposed=(before.proposed or 0) + len(rejections),
                    verified=before.verified or 0,
                    rejected=(before.rejected or 0) + len(rejections),
                ),
                rejections=[*self._record.rejections, *rejections],
            )
        return fitted

    @staticmethod
    def _misfits(reply: ParsedReply, key: str) -> dict[int, list[str]] | None:
        """The reasons each unit under `key` does not fit, by position; None if some problem is
        not inside one unit (or there is nothing to say), so the reply cannot be sorted."""
        if not reply.findings:
            return None
        inside = re.compile(rf"^\$\.{re.escape(key)}\[(\d+)\]")
        found: dict[int, list[str]] = {}
        for finding in reply.findings:
            match = inside.match(finding.unit_ref or "")
            if match is None:
                return None
            where = (finding.unit_ref or "")[match.end() :].lstrip(".") or "the unit"
            found.setdefault(int(match.group(1)), []).append(f"{where} {finding.reason}")
        return found

    def _request_item(
        self,
        rendered: RenderedPrompt,
        number: int,
        unit: str | None,
        max_tokens: int,
        effort: Effort | None,
        system: str | None,
        images: Sequence[ImageInput],
    ) -> JsonValue:
        return {
            "call": number,
            "stage": self.stage_name,
            "unit": unit,
            "prompt": {
                "id": rendered.prompt_id,
                "version": rendered.version,
                "template_hash": rendered.template_hash,
            },
            "task_kind": rendered.task_kind,
            "max_tokens": max_tokens,
            "effort": effort,
            "system": system,
            "user_text": rendered.text,
            "images": [
                {
                    "media_type": image.media_type,
                    "bytes": len(image.data),
                    "sha256": hashlib.sha256(image.data).hexdigest(),
                }
                for image in images
            ],
        }

    def _send(
        self,
        rendered: RenderedPrompt,
        number: int,
        unit: str | None,
        max_tokens: int,
        effort: Effort | None,
        system: str | None,
        images: Sequence[ImageInput],
    ) -> str:
        if self._gateway is None:
            raise RunFailed("config", "No model gateway is available to this run.")
        try:
            request = GatewayRequest(
                task_kind=rendered.task_kind,
                stage=self.stage_name,
                unit=unit,
                prompt_id=rendered.prompt_id,
                prompt_version=rendered.version,
                system=system,
                user_text=rendered.text,
                max_tokens=max_tokens,
                effort=effort,
                output_schema=rendered.schema,
                images=tuple(images),
            )
        except ValidationError:
            raise RunFailed(
                "bad_request", "The request could not be built from the inputs. Nothing was sent."
            ) from None
        try:
            result = self._gateway.complete(
                request,
                # Qualified by the initiative: run ids restart at run-0001 in each one, and
                # the call log is one file for all of them.
                run_id=f"{self.initiative_id}/{self.run_id}",
                should_stop=self._cancel.is_set,
            )
        except GatewayError as error:
            self._count_attempts(error.attempts)
            self._note_log_status(error.log_status, number)
            self._store.add_response(
                {
                    "call": number,
                    "error": {
                        "kind": error.kind,
                        "message": error.message,
                        "retryable": error.retryable,
                        "attempts": error.attempts,
                        "request_id": error.request_id,
                    },
                }
            )
            if error.kind == "cancelled":
                raise RunCancelled from None
            raise RunFailed.from_gateway(error) from None
        self._count_attempts(result.attempts)
        self._note_log_status(result.log_status, number)
        self._note_model(result.model_served)
        self._store.add_response(
            {
                "call": number,
                "text": result.text,
                "stop_reason": result.stop_reason,
                "model": result.model_served,
                "tokens": {"input": result.input_tokens, "output": result.output_tokens},
                "request_id": result.request_id,
                "attempts": result.attempts,
                "latency_ms": result.latency_ms,
                "replayed": False,
            }
        )
        return result.text

    def _replay(self, rendered: RenderedPrompt, number: int) -> str:
        if self._recording is None:
            raise RunFailed(
                "recording_missing",
                "This reference run has no recording to replay. No call was made.",
            )
        if number > len(self._recording.calls):
            raise RunFailed(
                "recording_exhausted",
                f"The recording holds {len(self._recording.calls)} repl"
                f"{'y' if len(self._recording.calls) == 1 else 'ies'} and the run needed more. "
                "No live call was made in its place.",
            )
        recorded = self._recording.calls[number - 1]
        if (recorded.prompt_id, recorded.prompt_version) != (rendered.prompt_id, rendered.version):
            raise RunFailed(
                "recording_mismatch",
                f"Call {number} of the recording was made with {recorded.prompt_id} version "
                f"{recorded.prompt_version}, not {rendered.prompt_id} version {rendered.version}. "
                "No live call was made in its place.",
            )
        self._store.add_response(
            {"call": number, "text": recorded.text, "model": recorded.model, "replayed": True}
        )
        return recorded.text

    def _count_attempts(self, attempts: int) -> None:
        with self._lock:
            self._update(attempts=self._record.attempts + attempts)

    def _note_log_status(self, log_status: str, number: int) -> None:
        """The gateway sends the reply on when it cannot write the call log, so the caller can act
        (AIS-20). The run says so: a call with no log line is a hole in the audit trail."""
        if log_status == "failed":
            self.warn(
                f"The call log could not be written for call {number} of this run, so the audit "
                "trail for that call is missing."
            )

    def _note_model(self, model: str) -> None:
        with self._lock:
            known = self._record.models
            if model != NOT_RECORDED and model not in known:
                self._update(models=sorted([*known, model]))

    def _parse(self, rendered: RenderedPrompt, number: int, text: str) -> ParsedReply:
        value, problem = parse_reply(text)
        findings = [problem] if problem is not None else []
        if problem is None:
            findings = schema_valid(value, rendered.schema)
        if findings:
            shown = [
                f"{finding.unit_ref} {finding.reason}" if finding.unit_ref else finding.reason
                for finding in findings[:SHOWN_SCHEMA_PROBLEMS]
            ]
            more = len(findings) - len(shown)
            reason = "; ".join(shown) + (f"; and {more} more" if more > 0 else "")
            with self._lock:
                failure = ParseFailure(call=number, reason=reason[:MAX_PARSE_REASON])
                self._update(parse_failures=[*self._record.parse_failures, failure])
            # An instruction the model reported is still reported when the rest of the reply
            # did not fit: a document that also upsets the schema must not hide its own flag.
            self._note_flags(value)
            return ParsedReply(call=number, text=text, value=None, findings=findings, raw=value)
        self._note_flags(value)
        return ParsedReply(call=number, text=text, value=value, findings=[], raw=value)

    def _note_flags(self, value: JsonValue) -> None:
        """Instructions the model found inside the documents and ignored (AIS-06). The prompts ask
        for them under `flags`; they are listed on the run so a person sees them."""
        if not isinstance(value, dict):
            return
        raw = value.get("flags")
        if not isinstance(raw, list):
            return
        found: list[RunFlag] = []
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            text = entry.get("text")
            if entry.get("kind") == "embedded_instruction" and isinstance(text, str):
                found.append(RunFlag(kind="embedded_instruction", text=text[:MAX_FLAG_TEXT]))
        if found:
            with self._lock:
                self._update(flags=[*self._record.flags, *found])

    # --- units and results --------------------------------------------------------------------

    def account(
        self,
        rendered: RenderedPrompt,
        proposed: Sequence[str],
        findings: Sequence[Finding],
        *,
        ran: Collection[str],
    ) -> list[str]:
        """Count the units a model proposed against what the verifiers found. A unit is verified
        when no verifier rejected it. Returns the verified ids. Counts add up over several calls.

        It fails closed (non-negotiable 3, AIS-08):
        - The verifiers the prompt names (its meta.json) must all be in `ran`, and every name in
          `ran` must be a verifier that exists. A prompt whose verifiers are not built cannot be
          run to a verified result: that is a gap, not a pass. Otherwise a stage that checked
          nothing could report every unit verified.
        - A reject finding that names no unit proposed here is about the reply as a whole (a map
          with no single root, say). None of the reply's units is then verified, the finding is
          listed, and the run fails with Retry offered. The counts and the list never disagree."""
        needed = [name for name in rendered.verifiers if name != "schema_valid"]
        missing = [name for name in needed if name not in ran]
        unknown = sorted(set(ran) - BUILT)
        if missing or unknown:
            unbuilt = [name for name in missing if name not in BUILT]
            said = []
            if unbuilt:
                said.append(f"not built: {', '.join(unbuilt)}")
            if [name for name in missing if name in BUILT]:
                said.append(f"not run: {', '.join(name for name in missing if name in BUILT)}")
            if unknown:
                said.append(f"named but do not exist: {', '.join(unknown)}")
            raise RunFailed(
                "verifier_missing",
                f"The prompt {rendered.prompt_id} needs verifiers that were not all run "
                f"({'; '.join(said)}). No unit was counted as verified.",
            )
        ids = list(dict.fromkeys(proposed))
        listed = set(ids)
        rejects = [finding for finding in findings if finding.action == "reject"]
        whole = [finding for finding in rejects if finding.unit_ref not in listed]
        rejected = set(ids) if whole else {f.unit_ref for f in rejects if f.unit_ref in listed}
        rejections = [
            Rejection(unit=f.unit_ref, verifier=f.verifier, reason=f.reason[:MAX_REASON])
            for f in rejects
        ]
        reviews = [
            ReviewFlag(unit=f.unit_ref, verifier=f.verifier, reason=f.reason[:MAX_REASON])
            for f in findings
            if f.action == "review"
        ]
        with self._lock:
            before = self._record.counts
            self._update(
                counts=Counts(
                    proposed=(before.proposed or 0) + len(ids),
                    verified=(before.verified or 0) + len(ids) - len(rejected),
                    rejected=(before.rejected or 0) + len(rejected),
                ),
                rejections=[*self._record.rejections, *rejections],
                reviews=[*self._record.reviews, *reviews],
            )
        if whole:
            first = whole[0]
            raise RunFailed(
                "reply_rejected",
                f"The reply failed a check that applies to it as a whole ({first.verifier}: "
                f"{first.reason[:MAX_REASON]}), so none of its units was kept.",
                retryable=True,
            )
        return [unit for unit in ids if unit not in rejected]

    def keep_result(self, data: JsonValue, *, units: int) -> None:
        """Keep the verified output of the run in result.json (what a module promotes to units
        when a person accepts it). Written at once, so a later failure or Cancel keeps it.

        `units` is how many verified units the file now holds. The run says "kept" from this
        number, not from the counts: a unit that was counted verified and never stored is not
        kept. Each call replaces the file, so pass the total it holds.

        A stage cannot keep more units than the verifiers passed (non-negotiable 3, AIS-08): a
        number above the verified count is refused, and nothing is stored."""
        with self._lock:
            verified = self._record.counts.verified or 0
        if units < 0 or units > verified:
            raise RunFailed(
                "kept_exceeds_verified",
                f"A stage tried to keep {units} unit(s), but {verified} were verified. "
                "Nothing was stored.",
            )
        self._store.save_result(data)
        with self._lock:
            self._update(result_ref=file_ref(self.run_id, "result"), kept=units)

    def warn(self, text: str) -> None:
        with self._lock:
            self._update(warnings=[*self._record.warnings, text])

    # --- the end ------------------------------------------------------------------------------

    def finalize(self, *, cancelled: bool, failure: RunFailed | None) -> RunRecord:
        """End the run: its status, its stages, what failed and what was kept. Written last, and
        with the initiative's updated time touched once."""
        with self._lock:
            record = self._record
            verified = record.counts.verified or 0
            # Kept means stored: a unit counted as verified but never written to the result
            # is not kept, and the run must not say it is.
            kept_units = record.kept or 0
            kept = kept_units > 0
            stages = [
                stage.model_copy(update={"status": self._ended_stage(stage, failure)})
                for stage in record.stages
            ]
            warnings = list(record.warnings)
            if record.flags:
                # Only the model's own report: its flag text is not checked against the documents.
                warnings.append(
                    f"The model reported {len(record.flags)} instruction(s) inside the documents. "
                    "This is the model's own report and was not checked, so look at what was "
                    "flagged."
                )
            if record.reviews:
                warnings.append(
                    f"{len(record.reviews)} point(s) passed their checks but were flagged for a "
                    "person to review."
                )
            counts = record.counts
            if failure is None and not cancelled and counts.proposed and not verified:
                warnings.append("Every unit was rejected, so none was kept.")
            if failure is not None:
                status = "failed"
            elif cancelled:
                status = "partial" if kept else "cancelled"
            else:
                status = "completed"
            error = (
                RunError(
                    kind=failure.kind,
                    message=failure.message,
                    retryable=failure.retryable,
                    kept=self._kept(verified, kept_units),
                )
                if failure is not None
                else None
            )
            final = record.model_copy(
                update={
                    "status": status,
                    "stages": stages,
                    "warnings": warnings,
                    "error": error,
                    "ended_at": self._clock(),
                }
            )
            self._record = final
            self._store.save_record(final, final=True)
            self._closed = True
            return final

    @staticmethod
    def _ended_stage(stage: Stage, failure: RunFailed | None) -> StageStatus:
        if stage.status == "in_progress":
            return "failed" if failure is not None else "stopped"
        if stage.status == "waiting":
            return "not_run"
        return stage.status

    @staticmethod
    def _kept(verified: int, kept: int) -> str:
        if kept:
            return f"{kept} verified unit(s) were kept."
        if verified:
            return f"{verified} unit(s) passed their checks, but none was stored, so none was kept."
        return "No unit was kept."
