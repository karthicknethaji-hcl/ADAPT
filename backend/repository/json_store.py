"""The JSON file repository (spec 01 FND-14, FND-15; spec 08 USR-04).

One process only. Every read and every read-modify-write of a file holds that file's lock, and the
launcher starts exactly one worker, so the locks are enough. The locks are re-entrant, because a
method that holds one calls others that take it again. Lock order is always the units file, then
the initiative file; no code takes them the other way round.

A unit write and the initiative's updated_at are two separate atomic writes. A crash between them
leaves the units written and updated_at one write stale, which is harmless, and if only the second
fails the error says so.
"""

import secrets
import stat
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final

from pydantic import BaseModel, JsonValue, ValidationError

from app.actor import LOCAL_ACTOR
from repository.atomic import read_json, write_json_atomically
from repository.clock import Clock, utc_now
from repository.errors import (
    DataFolderUnreadable,
    DuplicateUnit,
    InvalidRecord,
    KindMismatch,
    ProtectedFieldChanged,
    RecordNotFound,
    RecordUnreadable,
    UnsafeIdentifier,
    WriteFailed,
)
from repository.interface import (
    InitiativeLoad,
    LoadedInitiative,
    UnreadableInitiative,
)
from repository.models import SCHEMA_VERSION, InitiativeRecord, Unit
from repository.paths import (
    INITIATIVE_ID_PATTERN,
    DataLayout,
    check_kind,
    check_unit_id,
)

MAX_REASON_CHARS: Final = 300
ID_ATTEMPTS: Final = 20
TOUCH_FAILED_KEPT: Final = "The units were saved; only the initiative's updated time is stale."


def new_initiative_id() -> str:
    return f"ini-{secrets.token_hex(4)}"


def _validation_reason(error: ValidationError) -> str:
    """Field names and rules only. pydantic's own text repeats the offending input."""
    parts = [
        f"{'.'.join(str(step) for step in item['loc']) or 'record'}: {item['msg']}"
        for item in error.errors(include_input=False, include_url=False)
    ]
    return "; ".join(parts)[:MAX_REASON_CHARS]


def _revalidated[ModelT: BaseModel](model: ModelT, what: str) -> ModelT:
    """Check a record again before it is written. model_copy(update=...) skips validation, so a
    careless copy could otherwise reach the disk and make the whole file unreadable."""
    try:
        return type(model).model_validate(model.model_dump(mode="json", warnings=False))
    except ValidationError as error:
        raise InvalidRecord(what, _validation_reason(error)) from None
    except RecursionError:
        raise InvalidRecord(what, "it is nested too deeply") from None


class JsonFileRepository:
    def __init__(
        self,
        data_dir: Path,
        *,
        clock: Clock = utc_now,
        new_id: Callable[[], str] = new_initiative_id,
    ) -> None:
        self._layout = DataLayout(data_dir)
        self._clock = clock
        self._new_id = new_id
        self._locks: dict[Path, threading.RLock] = {}
        self._locks_guard = threading.Lock()

    # --- locks and file helpers ---------------------------------------------------------------

    def _lock_for(self, path: Path) -> threading.RLock:
        with self._locks_guard:
            return self._locks.setdefault(path, threading.RLock())

    def _read_json(self, path: Path, what: str, identifier: str) -> JsonValue:
        display = self._layout.display(path)
        with self._lock_for(path):  # a reader never meets this process's own half-finished write
            try:
                return read_json(path, display=display)
            except FileNotFoundError:
                raise RecordNotFound(what, identifier) from None
            except OSError as error:
                raise RecordUnreadable(display, error.strerror or type(error).__name__) from None

    def _load[ModelT: BaseModel](
        self, path: Path, model: type[ModelT], what: str, identifier: str
    ) -> ModelT:
        data = self._read_json(path, what, identifier)
        try:
            return model.model_validate(data)
        except ValidationError as error:
            raise RecordUnreadable(self._layout.display(path), _validation_reason(error)) from None
        except RecursionError:
            raise RecordUnreadable(self._layout.display(path), "it is nested too deeply") from None

    def _write(self, path: Path, data: JsonValue) -> None:
        write_json_atomically(path, data, display=self._layout.display(path))

    # --- initiatives --------------------------------------------------------------------------

    def create_initiative(self, name: str) -> InitiativeRecord:
        for _ in range(ID_ATTEMPTS):
            initiative_id = self._new_id()
            directory = self._layout.initiative_dir(initiative_id)
            path = self._layout.initiative_file(initiative_id)
            # The lock covers the folder and its first file, so a listing never sees the folder
            # without its initiative.json.
            with self._lock_for(path):
                try:
                    directory.mkdir(parents=True, exist_ok=False)
                except FileExistsError:
                    if directory.is_dir():
                        continue  # the id is taken; try another
                    raise WriteFailed(
                        self._layout.display(directory),
                        "a file is in the way of the initiatives folder",
                        retryable=False,
                    ) from None
                except OSError as error:
                    raise WriteFailed(
                        self._layout.display(directory),
                        error.strerror or type(error).__name__,
                        retryable=False,
                    ) from None
                now = self._clock()
                record = InitiativeRecord(
                    schema_version=SCHEMA_VERSION,
                    id=initiative_id,
                    name=name,
                    owner=LOCAL_ACTOR,
                    created_at=now,
                    updated_at=now,
                )
                try:
                    self._write(path, record.to_json())
                except WriteFailed:
                    self._remove_empty_folder(directory)
                    raise
                return record
        raise WriteFailed(
            "initiatives", "no unused initiative id was found after several tries", retryable=True
        )

    @staticmethod
    def _remove_empty_folder(directory: Path) -> None:
        try:
            directory.rmdir()
        except OSError:
            # Not empty, or in use. The folder then lists as unreadable ("initiative.json is
            # missing") instead of vanishing, so nothing is hidden. The write error is the news.
            return

    def get_initiative(self, initiative_id: str) -> InitiativeRecord:
        path = self._layout.initiative_file(initiative_id)
        record = self._load(path, InitiativeRecord, "initiative", initiative_id)
        if record.id != initiative_id:
            raise RecordUnreadable(self._layout.display(path), "id: does not match the folder name")
        return record

    def list_initiatives(self) -> list[InitiativeLoad]:
        try:
            directory = self._layout.initiatives_dir()
        except UnsafeIdentifier as error:
            raise DataFolderUnreadable("initiatives", error.rule) from None
        try:
            entries = (
                sorted(directory.iterdir(), key=lambda entry: entry.name)
                if directory.exists()
                else []
            )
        except OSError as error:
            raise DataFolderUnreadable(
                self._layout.display(directory), error.strerror or type(error).__name__
            ) from None
        loads: list[InitiativeLoad] = []
        for entry in entries:
            try:
                is_folder = stat.S_ISDIR(entry.stat().st_mode)
            except OSError as error:  # a dangling link, or a folder this account cannot open
                loads.append(
                    UnreadableInitiative(
                        folder=repr(entry.name),
                        path=self._layout.display(entry),
                        reason=error.strerror or type(error).__name__,
                    )
                )
                continue
            if is_folder:  # a stray file is not an initiative
                loads.append(self._load_listed(entry))
        return loads

    def _load_listed(self, folder: Path) -> InitiativeLoad:
        if not INITIATIVE_ID_PATTERN.fullmatch(folder.name):
            return UnreadableInitiative(
                folder=repr(folder.name),
                path=self._layout.display(folder),
                reason="the folder name is not a valid initiative id",
            )
        try:
            return LoadedInitiative(self.get_initiative(folder.name))
        except RecordNotFound:
            return UnreadableInitiative(
                folder=folder.name,
                path=self._layout.display(folder / "initiative.json"),
                reason="initiative.json is missing",
            )
        except RecordUnreadable as error:
            return UnreadableInitiative(folder=folder.name, path=error.path, reason=error.reason)
        except UnsafeIdentifier as error:  # a junction or link that leads out of the data folder
            return UnreadableInitiative(
                folder=folder.name, path=self._layout.display(folder), reason=error.rule
            )

    def save_initiative(self, record: InitiativeRecord) -> InitiativeRecord:
        path = self._layout.initiative_file(record.id)
        with self._lock_for(path):
            # An update only: it never creates an initiative or overwrites an unreadable one.
            current = self.get_initiative(record.id)
            if (record.owner, record.created_at) != (current.owner, current.created_at):
                raise ProtectedFieldChanged(("owner", "created_at"))
            stored = _revalidated(
                record.model_copy(update={"updated_at": self._clock()}), "initiative"
            )
            self._write(path, stored.to_json())
            return stored

    def _touch(self, initiative_id: str) -> None:
        path = self._layout.initiative_file(initiative_id)
        with self._lock_for(path):
            current = self.get_initiative(initiative_id)
            try:
                self._write(
                    path, current.model_copy(update={"updated_at": self._clock()}).to_json()
                )
            except WriteFailed as error:
                # The units were already written, so "the previous file is intact" would mislead.
                raise WriteFailed(
                    error.path, error.reason, retryable=error.retryable, kept=TOUCH_FAILED_KEPT
                ) from None

    # --- units --------------------------------------------------------------------------------

    def _read_units(self, initiative_id: str, kind: str) -> list[Unit]:
        path = self._layout.units_file(initiative_id, kind)
        try:
            data = self._read_json(path, "units", kind)
        except RecordNotFound:
            return []
        display = self._layout.display(path)
        if not isinstance(data, list):
            raise RecordUnreadable(display, "the file must hold a list of units")
        units: list[Unit] = []
        for index, item in enumerate(data, start=1):
            try:
                unit = Unit.from_json(item)
            except ValidationError as error:
                raise RecordUnreadable(
                    display, f"unit {index}: {_validation_reason(error)}"
                ) from None
            except RecursionError:
                raise RecordUnreadable(display, f"unit {index}: it is nested too deeply") from None
            if unit.kind != kind:
                raise RecordUnreadable(display, f"unit {index}: kind does not match the file")
            units.append(unit)
        return units

    def _write_units(self, initiative_id: str, kind: str, units: Sequence[Unit]) -> None:
        seen: set[str] = set()
        for unit in units:
            if unit.kind != kind:
                raise KindMismatch(unit.id, kind)
            if unit.id in seen:
                raise DuplicateUnit(unit.id)
            seen.add(unit.id)
        checked = [_revalidated(unit, f"unit {number}") for number, unit in enumerate(units, 1)]
        self._write(
            self._layout.units_file(initiative_id, kind),
            [unit.to_json() for unit in checked],
        )

    def list_units(self, initiative_id: str, kind: str) -> list[Unit]:
        kind = check_kind(kind)
        self.get_initiative(initiative_id)  # a missing initiative is an error, not "no units"
        return self._read_units(initiative_id, kind)

    def get_unit(self, initiative_id: str, kind: str, unit_id: str) -> Unit:
        check_unit_id(unit_id)
        for unit in self.list_units(initiative_id, kind):
            if unit.id == unit_id:
                return unit
        raise RecordNotFound("unit", unit_id)

    def put_unit(self, initiative_id: str, unit: Unit) -> None:
        path = self._layout.units_file(initiative_id, unit.kind)
        with self._lock_for(path):
            self.get_initiative(initiative_id)  # fail before writing if the initiative is gone
            units = self._read_units(initiative_id, unit.kind)
            index = next((i for i, existing in enumerate(units) if existing.id == unit.id), None)
            if index is None:
                units.append(unit)
            else:
                units[index] = unit
            self._write_units(initiative_id, unit.kind, units)
            self._touch(initiative_id)

    def update_unit(
        self, initiative_id: str, kind: str, unit_id: str, change: Callable[[Unit], Unit]
    ) -> Unit:
        """Read one unit, apply `change` to it and write it back, all under the file's lock, so
        two changes at once cannot lose one. If `change` raises, nothing is written."""
        check_unit_id(unit_id)
        path = self._layout.units_file(initiative_id, kind)
        with self._lock_for(path):
            self.get_initiative(initiative_id)
            units = self._read_units(initiative_id, kind)
            index = next((i for i, existing in enumerate(units) if existing.id == unit_id), None)
            if index is None:
                raise RecordNotFound("unit", unit_id)
            updated = change(units[index])
            if (updated.id, updated.kind) != (unit_id, kind):
                raise InvalidRecord("unit", "a change must not alter the unit's id or kind")
            units[index] = updated
            self._write_units(initiative_id, kind, units)
            self._touch(initiative_id)
            return updated

    def replace_units(self, initiative_id: str, kind: str, units: Sequence[Unit]) -> None:
        path = self._layout.units_file(initiative_id, kind)
        with self._lock_for(path):
            self.get_initiative(initiative_id)
            self._write_units(initiative_id, kind, units)
            self._touch(initiative_id)
