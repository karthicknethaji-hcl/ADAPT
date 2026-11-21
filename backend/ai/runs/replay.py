"""Reference runs: recorded replies, replayed and never re-called (spec 02 AIS-14, section 4.4).

A live run stores every reply it received in response.json (AIS-21). A reference run replays such
a recording through the same stages, the same verifiers and the same record, with no call to the
gateway, and its content carries the Reference run badge. Making the switch is the user's choice:
nothing here is automatic (AIS-14).

Which recording a screen offers is a decision for the module and for Nethaji. M3 builds the
mechanism and tests it with synthetic recordings; it records nothing from BASF material.
"""

from pydantic import JsonValue, ValidationError

from ai.runs.context import RecordedCall, Recording
from ai.runs.models import RunRecord
from repository.errors import RecordUnreadable
from repository.interface import Repository


class RecordingUnusable(Exception):
    """The run cannot be replayed. The message says why, and nothing was called."""


def recording_from_run(repository: Repository, initiative_id: str, run_id: str) -> Recording:
    """The replies of a finished run, in call order. A run that failed, was cancelled, or has a
    call without a reply is not a recording: a replay of it would show something that never
    completed as if it had."""
    try:
        record = RunRecord.model_validate(repository.read_run_file(initiative_id, run_id, "run"))
    except ValidationError:
        raise RecordingUnusable(f"Run {run_id} has a record that cannot be read.") from None
    if record.status != "completed":
        raise RecordingUnusable(
            f"Run {run_id} ended as {record.status}, so it cannot be replayed. "
            "Only a completed run can."
        )
    requests = _as_list(repository.read_run_file(initiative_id, run_id, "request"), "request")
    responses = _as_list(repository.read_run_file(initiative_id, run_id, "response"), "response")
    if len(requests) != len(responses) or not requests:
        raise RecordingUnusable(f"Run {run_id} holds no complete set of calls to replay.")
    calls: list[RecordedCall] = []
    for request, response in zip(requests, responses, strict=True):
        if not (isinstance(request, dict) and isinstance(response, dict)):
            raise RecordingUnusable(f"Run {run_id} holds a call that cannot be read.")
        if request.get("call") != response.get("call"):
            raise RecordingUnusable(f"Run {run_id} holds a request and a reply that do not match.")
        prompt = request.get("prompt")
        text = response.get("text")
        if not isinstance(prompt, dict) or not isinstance(text, str):
            raise RecordingUnusable(f"Run {run_id} holds a call without a reply to replay.")
        prompt_id, version = prompt.get("id"), prompt.get("version")
        if not isinstance(prompt_id, str) or not isinstance(version, int):
            raise RecordingUnusable(f"Run {run_id} holds a call that names no prompt version.")
        model = response.get("model")
        calls.append(
            RecordedCall(
                prompt_id=prompt_id,
                prompt_version=version,
                text=text,
                model=model if isinstance(model, str) else "Not recorded",
            )
        )
    return Recording(calls=tuple(calls))


def _as_list(data: JsonValue, name: str) -> list[JsonValue]:
    if not isinstance(data, list):
        raise RecordUnreadable(f"{name}.json", "the file must hold a list")
    return data
