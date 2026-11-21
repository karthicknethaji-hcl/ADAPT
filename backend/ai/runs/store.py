"""Where a run keeps its record and what it sent and received (spec 02 AIS-21, section 4.4).

Four files under `runs/<run-id>/` in the initiative's folder, behind the repository interface:
- run.json       the run record, written at every change and once more, finally, when the run ends
- request.json   every prompt sent, in call order (the full text: it is how a run is audited)
- response.json  every reply received, in call order (a reference run replays these)
- result.json    what the run kept: the verified output

They live in the gitignored data folder and are never sent anywhere (AIS-21). The record is written
at every change without touching the initiative's updated time; the last write touches it once, so
Home's "Updated" moves when a run ends and not at every stage.
"""

import threading
from typing import Final

from pydantic import JsonValue

from ai.runs.models import RunRecord
from repository.interface import Repository

RUNS_FOLDER: Final = "runs"


def file_ref(run_id: str, name: str) -> str:
    """The path of a run file as the record names it, relative to the initiative's folder."""
    return f"{RUNS_FOLDER}/{run_id}/{name}.json"


def _call_number(item: JsonValue) -> int:
    """The number of the call an entry belongs to (every entry carries one); 0 if it has none."""
    if isinstance(item, dict):
        number = item.get("call")
        if isinstance(number, int) and not isinstance(number, bool):
            return number
    return 0


class RunStore:
    def __init__(self, repository: Repository, initiative_id: str, run_id: str) -> None:
        self._repository = repository
        self._initiative_id = initiative_id
        self._run_id = run_id
        self._requests: list[JsonValue] = []
        self._responses: list[JsonValue] = []
        self._lock = threading.Lock()

    def save_record(self, record: RunRecord, *, final: bool = False) -> None:
        """Write the record. Raises a RepositoryError if it cannot be written; RecordNotFound when
        the initiative was deleted meanwhile."""
        data: JsonValue = record.model_dump(mode="json")
        self._repository.write_run_file(self._initiative_id, self._run_id, "run", data, touch=final)

    def add_request(self, item: JsonValue) -> None:
        self._add("request", self._requests, item)

    def add_response(self, item: JsonValue) -> None:
        self._add("response", self._responses, item)

    def _add(self, name: str, items: list[JsonValue], item: JsonValue) -> None:
        """Add one entry and write the whole file, both inside the lock. A snapshot taken inside
        the lock but written outside it can reach the disk after a newer one and drop its entry,
        so two calls running together would lose a line of the audit trail (AIS-21) and a replay
        would play the wrong reply. The entries are kept in call order whatever order they arrive
        in, because a replay pairs them by position (AIS-14)."""
        with self._lock:
            items.append(item)
            items.sort(key=_call_number)  # stable: entries of one call keep their order
            self._repository.write_run_file(self._initiative_id, self._run_id, name, list(items))

    def save_result(self, data: JsonValue) -> None:
        self._repository.write_run_file(self._initiative_id, self._run_id, "result", data)
