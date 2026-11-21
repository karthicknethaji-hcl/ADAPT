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
        with self._lock:
            self._requests.append(item)
            snapshot = list(self._requests)
        self._repository.write_run_file(self._initiative_id, self._run_id, "request", snapshot)

    def add_response(self, item: JsonValue) -> None:
        with self._lock:
            self._responses.append(item)
            snapshot = list(self._responses)
        self._repository.write_run_file(self._initiative_id, self._run_id, "response", snapshot)

    def save_result(self, data: JsonValue) -> None:
        self._repository.write_run_file(self._initiative_id, self._run_id, "result", data)
