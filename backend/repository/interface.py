"""The repository interface (spec 01 FND-14). Screens and services depend on this, not on files,
so a database can replace the JSON store later without touching them (spec 08 section 5.3).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from pydantic import JsonValue

from repository.models import InitiativeRecord, Unit


@dataclass(frozen=True)
class LoadedInitiative:
    record: InitiativeRecord


@dataclass(frozen=True)
class UnreadableInitiative:
    """An initiative folder that could not be used. `path` is relative to the data folder."""

    folder: str
    path: str
    reason: str


InitiativeLoad = LoadedInitiative | UnreadableInitiative


class Repository(Protocol):
    def create_initiative(self, name: str) -> InitiativeRecord:
        """Create an initiative owned by the local actor. Raises WriteFailed."""
        ...

    def get_initiative(self, initiative_id: str) -> InitiativeRecord:
        """Raises UnsafeIdentifier, RecordNotFound or RecordUnreadable."""
        ...

    def list_initiatives(self) -> list[InitiativeLoad]:
        """Every initiative folder, by id. One that cannot be read is listed as unreadable and
        never hides the others. Raises DataFolderUnreadable if the folder cannot be listed."""
        ...

    def save_initiative(self, record: InitiativeRecord) -> InitiativeRecord:
        """Write the record with a fresh updated_at and return what was stored. Last writer wins:
        do not use it to change fields of a record read earlier; use update_initiative."""
        ...

    def update_initiative(
        self, initiative_id: str, change: Callable[[InitiativeRecord], InitiativeRecord]
    ) -> InitiativeRecord:
        """Apply `change` to the stored initiative under the file's lock and return the result,
        with a fresh updated_at. `change` must be pure and quick and may not write to the
        repository. If it raises, nothing is written. It may not alter the id, owner or created_at.
        Raises UnsafeIdentifier, RecordNotFound, RecordUnreadable, InvalidRecord or WriteFailed."""
        ...

    def list_units(self, initiative_id: str, kind: str) -> list[Unit]:
        """The units of one kind in stored order. An initiative with none returns an empty list.
        Raises UnsafeIdentifier, RecordNotFound (no such initiative) or RecordUnreadable."""
        ...

    def get_unit(self, initiative_id: str, kind: str, unit_id: str) -> Unit:
        """Raises RecordNotFound if the initiative has no such unit. Do not follow it with
        put_unit to change the unit: a change made in between is lost. Use update_unit."""
        ...

    def update_unit(
        self, initiative_id: str, kind: str, unit_id: str, change: Callable[[Unit], Unit]
    ) -> Unit:
        """Apply `change` to one stored unit under the file's lock and return the result.
        `change` must be pure and quick (the lock is held while it runs, so no network call) and
        may not write to the repository: that raises InvalidRecord. If `change` raises, nothing
        is written. It may not alter the unit's id or kind."""
        ...

    def put_unit(self, initiative_id: str, unit: Unit) -> None:
        """Replace the unit with the same id in place, or append it. Touches updated_at."""
        ...

    def replace_units(self, initiative_id: str, kind: str, units: Sequence[Unit]) -> None:
        """Replace every unit of one kind, in the order given. Touches updated_at."""
        ...

    def read_records(self, initiative_id: str, name: str) -> JsonValue:
        """A structural record file, stored as recorded (M2 change request, decision D2).
        Raises UnsafeIdentifier, RecordNotFound (no initiative, or no such file) or
        RecordUnreadable."""
        ...

    def write_records(self, initiative_id: str, name: str, data: JsonValue) -> None:
        """Replace a records file atomically. Touches updated_at."""
        ...

    def create_run(self, initiative_id: str) -> str:
        """Reserve the next run id of the initiative (run-0001, run-0002, ...) and make its folder.
        Two callers never get the same id. Raises UnsafeIdentifier, RecordNotFound (no such
        initiative), RecordUnreadable or WriteFailed."""
        ...

    def list_runs(self, initiative_id: str) -> list[str]:
        """The run ids of the initiative, oldest first. None yet returns an empty list. Raises
        UnsafeIdentifier or RecordNotFound (no such initiative)."""
        ...

    def read_run_file(self, initiative_id: str, run_id: str, name: str) -> JsonValue:
        """One file of a run (run, request, response or result). Raises UnsafeIdentifier,
        RecordNotFound (no initiative, no run or no such file) or RecordUnreadable."""
        ...

    def write_run_file(
        self,
        initiative_id: str,
        run_id: str,
        name: str,
        data: JsonValue,
        *,
        touch: bool = False,
    ) -> None:
        """Replace a file of an existing run atomically. The initiative's updated_at is touched
        only when `touch` is true: a run writes its record at every stage, and that is not a change
        to the initiative until the run ends. Raises RecordNotFound when the initiative or the run
        is gone (for example the initiative was deleted meanwhile)."""
        ...

    def write_upload(
        self,
        initiative_id: str,
        filename: str,
        data: bytes | bytearray,
        *,
        subfolder: str | None = None,
    ) -> None:
        """Store a source file or a page image under the initiative's uploads folder, atomically.
        Touches updated_at."""
        ...

    def read_upload(
        self, initiative_id: str, filename: str, *, subfolder: str | None = None
    ) -> bytes:
        """The bytes of one file in the initiative's uploads folder (or a subfolder of it). Raises
        UnsafeIdentifier (a name or subfolder that is not a plain file name), RecordNotFound (no
        such initiative, or no such file) or RecordUnreadable (it is a folder, or cannot be
        opened)."""
        ...

    def read_cache(self, name: str) -> JsonValue | None:
        """A derived file that can always be rebuilt (the Home index). None if it is missing or
        cannot be read: a cache is never the source of truth, so a bad one is simply rebuilt."""
        ...

    def write_cache(self, name: str, data: JsonValue) -> None:
        """Replace a derived file atomically. Raises WriteFailed, and the caller carries on without
        it: a cache that cannot be written only costs a rebuild next time."""
        ...

    def list_uploads(self, initiative_id: str, *, subfolder: str | None = None) -> list[str]:
        """The names of the files in the initiative's uploads folder (or a subfolder of it), sorted.
        A folder with none, or that does not exist yet, returns an empty list. Raises
        UnsafeIdentifier or RecordNotFound (no such initiative)."""
        ...

    def change_marker(self, initiative_id: str) -> str:
        """Text that changes whenever any file of the initiative changes (path, size or time),
        including a hand edit that left updated_at alone. A derived view is kept only while it and
        updated_at both match. Raises UnsafeIdentifier, RecordNotFound or RecordUnreadable."""
        ...

    def delete_initiative(self, initiative_id: str) -> str | None:
        """Remove the initiative and everything under it, uploads included (spec 03 HOM-11).
        The folder is moved aside in one step, so the initiative disappears at once and is never
        listed half deleted. Returns None when everything was removed, or the name of what could
        not be removed yet (it is removed when the app next starts). Raises UnsafeIdentifier,
        RecordNotFound or DeleteFailed (the move failed: nothing was removed)."""
        ...
