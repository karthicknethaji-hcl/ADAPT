"""The JSON file repository (spec 01 FND-14, FND-15; spec 08 USR-04).

One process only. Every read and every read-modify-write of a file holds that file's lock, and the
launcher starts exactly one worker, so the locks are enough. The locks live in one process-wide
table keyed by the file's path, so two repository objects on the same folder share them. They are
re-entrant, because a method that holds one calls others that take it again. Lock order is always
the units file, then the initiative file; no code takes them the other way round.

A read-modify-write must go through update_unit or update_initiative. get_unit followed by put_unit,
or get_initiative followed by save_initiative, is two separate lock holds, so a change made in
between is lost. The change function given to update_unit or update_initiative runs while the lock
is held: it must be pure and quick (no network call, no waiting), and it may not write to the
repository, which is refused.

A unit write and the initiative's updated_at are two separate atomic writes. A crash between them
leaves the units written and updated_at one write stale, which is harmless, and if only the second
fails the error says so.
"""

import contextlib
import hashlib
import os
import secrets
import stat
import threading
import time
from collections import OrderedDict
from collections.abc import Callable, Iterable, Iterator, Sequence
from pathlib import Path
from typing import Final

from pydantic import BaseModel, JsonValue, ValidationError

from app.actor import LOCAL_ACTOR
from repository.atomic import (
    read_bytes,
    read_json,
    remove_tree_with_retries,
    rename_with_retries,
    write_bytes_atomically,
    write_json_atomically,
)
from repository.clock import Clock, utc_now
from repository.errors import (
    DataFolderUnreadable,
    DeleteFailed,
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
    RUN_ID_PATTERN,
    DataLayout,
    check_kind,
    check_run_file,
    check_run_id,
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
    except ValidationError as error:  # before ValueError: pydantic's error is a ValueError too
        raise InvalidRecord(what, _validation_reason(error)) from None
    except RecursionError:
        raise InvalidRecord(what, "it is nested too deeply") from None
    except (
        ValueError
    ):  # pydantic: "Maximum serialization depth exceeded" for deep pass-through data
        raise InvalidRecord(what, "it is nested too deeply to store") from None


# One table for the whole process, so a second JsonFileRepository on the same folder (one per
# request, say) takes the same locks as the first. Keys are the normalised path text.
_LOCKS: Final[dict[str, threading.RLock]] = {}
_LOCKS_GUARD: Final = threading.Lock()
# Set while update_unit or update_initiative runs a caller's change function on this thread.
_IN_CHANGE: Final = threading.local()


_Stamp = tuple[int, int, int]
# A file written less than this long ago is not cached: a second write inside one timer tick of the
# file system can leave the modification time and size as they were (M9, spec 09 section 4.1).
_RECENT_WRITE_NS: Final = 2_000_000_000
_CACHE_LIMIT: Final = 1024


def _stamp(path: Path) -> _Stamp | None:
    """What identifies this version of a file: modified time, size and file index. None when the
    file is missing or was written in the last two seconds, so it is read from disk."""
    try:
        info = path.stat()
    except OSError:
        return None
    if time.time_ns() - info.st_mtime_ns < _RECENT_WRITE_NS:
        return None
    return (info.st_mtime_ns, info.st_size, info.st_ino)


def _json_copy(value: object) -> object:
    """A copy of a JSON-like value: lists and dicts are made new, everything else is immutable."""
    if isinstance(value, list):
        return [_json_copy(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_copy(item) for key, item in value.items()}
    return value


def _fresh[RecordT: BaseModel](record: RecordT) -> RecordT:
    """A copy that shares nothing mutable with the original. A Unit is frozen, but its lists and
    dicts are not; pydantic's deep copy of 22,000 units took 1.7 s of one Overview read, so the
    containers are copied by hand and the strings and numbers, which cannot change, are shared."""
    if not isinstance(record, Unit):
        return record.model_copy(deep=True)
    copy = record.model_copy()
    for name, value in copy.__dict__.items():
        if isinstance(value, list | dict):
            copy.__dict__[name] = _json_copy(value)
    extra = copy.__pydantic_extra__
    if extra is not None:
        object.__setattr__(copy, "__pydantic_extra__", {k: _json_copy(v) for k, v in extra.items()})
    return copy


class _ReadCache:
    """Parsed, validated records (a Unit, an InitiativeRecord) by file path, valid while the file's
    stamp is the same. A read of one initiative reads the same few dozen files again and again (the
    Overview alone made 450 reads); this gives back what the first read made. Never a stale answer:
    a changed file has a different stamp, and a write drops its entry.

    Every record goes in and comes out as a deep copy: a unit is frozen, but its lists and dicts are
    not, and a caller that changed one must not change what the next reader gets. The oldest entry
    is evicted when the cache is full, so a big initiative cannot empty it for everyone else."""

    def __init__(self) -> None:
        self._items: OrderedDict[str, tuple[_Stamp, tuple[BaseModel, ...]]] = OrderedDict()
        self._guard = threading.Lock()

    def get(self, path: Path, stamp: _Stamp) -> list[BaseModel] | None:
        key = os.path.normcase(str(path))
        with self._guard:
            held = self._items.get(key)
            if held is None or held[0] != stamp:
                return None
            self._items.move_to_end(key)
            records = held[1]
        return [_fresh(record) for record in records]

    def put(self, path: Path, stamp: _Stamp, records: Sequence[BaseModel]) -> None:
        copies = tuple(_fresh(record) for record in records)
        with self._guard:
            key = os.path.normcase(str(path))
            self._items[key] = (stamp, copies)
            self._items.move_to_end(key)
            while len(self._items) > _CACHE_LIMIT:
                self._items.popitem(last=False)

    def drop(self, path: Path) -> None:
        with self._guard:
            self._items.pop(os.path.normcase(str(path)), None)


def _lock_for(path: Path) -> threading.RLock:
    key = os.path.normcase(str(path))
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(key, threading.RLock())


def _refuse_write_inside_a_change() -> None:
    if getattr(_IN_CHANGE, "active", False):
        raise InvalidRecord(
            "change", "a change function must not write to the repository; return the new value"
        )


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
        self._cache = _ReadCache()

    # --- locks and file helpers ---------------------------------------------------------------

    def _apply_change[ValueT](self, change: Callable[[ValueT], ValueT], value: ValueT) -> ValueT:
        """Run a caller's change function with writes refused, so it cannot be overwritten by the
        outer write that follows it."""
        previous = getattr(_IN_CHANGE, "active", False)
        _IN_CHANGE.active = True
        try:
            return change(value)
        finally:
            _IN_CHANGE.active = previous

    def _read_json(self, path: Path, what: str, identifier: str) -> JsonValue:
        display = self._layout.display(path)
        with _lock_for(path):  # a reader never meets this process's own half-finished write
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
        self._cache.drop(path)
        write_json_atomically(path, data, display=self._layout.display(path))
        self._cache.drop(path)

    @contextlib.contextmanager
    def _writing(self, initiative_id: str, path: Path) -> Iterator[None]:
        """The initiative's lock, then the file's. Every write takes the initiative's first, and so
        does delete_initiative, so a delete never moves the folder out from under a write that has
        started, and a write that comes after it finds the initiative gone before it writes."""
        with _lock_for(self._layout.initiative_file(initiative_id)), _lock_for(path):
            yield

    @staticmethod
    def _refuse_a_foreign_import(record: InitiativeRecord, units: Iterable[Unit]) -> None:
        """A unit marked reference_import may live only in the reference initiative (non-negotiable
        4: replayed content is the Reference run, never mixed with anything else)."""
        if record.reference:
            return
        for unit in units:
            if unit.origin == "reference_import":
                raise InvalidRecord(
                    "unit",
                    f"unit {unit.id}: origin reference_import is allowed only in the reference "
                    "initiative",
                )

    # --- initiatives --------------------------------------------------------------------------

    def _new_record(self, initiative_id: str, name: str) -> InitiativeRecord:
        now = self._clock()
        try:
            return InitiativeRecord(
                schema_version=SCHEMA_VERSION,
                id=initiative_id,
                name=name,
                owner=LOCAL_ACTOR,
                created_at=now,
                updated_at=now,
            )
        except ValidationError as error:
            raise InvalidRecord("initiative", _validation_reason(error)) from None

    def create_initiative(self, name: str) -> InitiativeRecord:
        _refuse_write_inside_a_change()
        for _ in range(ID_ATTEMPTS):
            initiative_id = self._new_id()
            directory = self._layout.initiative_dir(initiative_id)
            path = self._layout.initiative_file(initiative_id)
            # The record is built before the folder is made, so a bad name or clock leaves nothing
            # behind. The lock covers the folder and its first file, so a listing never sees the
            # folder without its initiative.json.
            record = self._new_record(initiative_id, name)
            with _lock_for(path):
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
        stamp = _stamp(path)
        held = self._cache.get(path, stamp) if stamp is not None else None
        if held and isinstance(held[0], InitiativeRecord):
            return held[0]
        record = self._load(path, InitiativeRecord, "initiative", initiative_id)
        if record.id != initiative_id:
            raise RecordUnreadable(self._layout.display(path), "id: does not match the folder name")
        if stamp is not None and _stamp(path) == stamp:
            self._cache.put(path, stamp, [record])  # only a record that passed the check is kept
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
        """Last writer wins: a copy read earlier overwrites a change made since. To change fields
        of the stored record, use update_initiative."""
        _refuse_write_inside_a_change()
        path = self._layout.initiative_file(record.id)
        with _lock_for(path):
            # An update only: it never creates an initiative or overwrites an unreadable one.
            current = self.get_initiative(record.id)
            return self._store_initiative(path, current, record)

    def update_initiative(
        self, initiative_id: str, change: Callable[[InitiativeRecord], InitiativeRecord]
    ) -> InitiativeRecord:
        """Read the stored initiative, apply `change` and write the result, all under the file's
        lock, so two changes at once cannot lose one. If `change` raises, nothing is written."""
        _refuse_write_inside_a_change()
        path = self._layout.initiative_file(initiative_id)
        with _lock_for(path):
            current = self.get_initiative(initiative_id)
            changed = self._apply_change(change, current)
            if changed.id != initiative_id:
                raise InvalidRecord("initiative", "a change must not alter the initiative's id")
            return self._store_initiative(path, current, changed)

    def _store_initiative(
        self, path: Path, current: InitiativeRecord, record: InitiativeRecord
    ) -> InitiativeRecord:
        if (record.owner, record.created_at) != (current.owner, current.created_at):
            raise ProtectedFieldChanged(("owner", "created_at"))
        stored = _revalidated(record.model_copy(update={"updated_at": self._clock()}), "initiative")
        self._write(path, stored.to_json())
        return stored

    def _touch(self, initiative_id: str) -> None:
        path = self._layout.initiative_file(initiative_id)
        with _lock_for(path):
            current = self.get_initiative(initiative_id)
            try:
                try:
                    stored = _revalidated(
                        current.model_copy(update={"updated_at": self._clock()}), "initiative"
                    )
                except InvalidRecord as invalid:
                    raise WriteFailed(
                        self._layout.display(path), invalid.reason, retryable=False
                    ) from None
                self._write(path, stored.to_json())
            except WriteFailed as error:
                # The units were already written, so "the previous file is intact" would mislead.
                raise WriteFailed(
                    error.path, error.reason, retryable=error.retryable, kept=TOUCH_FAILED_KEPT
                ) from None

    # --- units --------------------------------------------------------------------------------

    def _read_units(self, initiative_id: str, kind: str) -> list[Unit]:
        path = self._layout.units_file(initiative_id, kind)
        stamp = _stamp(path)
        held = self._cache.get(path, stamp) if stamp is not None else None
        if held is not None:
            return [unit for unit in held if isinstance(unit, Unit)]  # copies, never shared
        units = self._read_units_from_disk(path, kind)
        if stamp is not None and _stamp(path) == stamp:
            self._cache.put(path, stamp, units)
        return units

    def _read_units_from_disk(self, path: Path, kind: str) -> list[Unit]:
        try:
            data = self._read_json(path, "units", kind)
        except RecordNotFound:
            return []
        display = self._layout.display(path)
        if not isinstance(data, list):
            raise RecordUnreadable(display, "the file must hold a list of units")
        units: list[Unit] = []
        seen: set[str] = set()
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
            if unit.id in seen:  # a hand edit; every later write would fail with DuplicateUnit
                raise RecordUnreadable(display, f"unit {index}: its id appears earlier in the file")
            seen.add(unit.id)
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
        _refuse_write_inside_a_change()
        path = self._layout.units_file(initiative_id, unit.kind)
        with self._writing(initiative_id, path):
            record = self.get_initiative(initiative_id)  # fail before writing if it is gone
            self._refuse_a_foreign_import(record, [unit])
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
        two changes at once cannot lose one. If `change` raises, nothing is written. `change` runs
        while the lock is held: keep it pure and quick, and do not write from it (refused)."""
        _refuse_write_inside_a_change()
        check_unit_id(unit_id)
        path = self._layout.units_file(initiative_id, kind)
        with self._writing(initiative_id, path):
            self.get_initiative(initiative_id)
            units = self._read_units(initiative_id, kind)
            index = next((i for i, existing in enumerate(units) if existing.id == unit_id), None)
            if index is None:
                raise RecordNotFound("unit", unit_id)
            updated = self._apply_change(change, units[index])
            if (updated.id, updated.kind) != (unit_id, kind):
                raise InvalidRecord("unit", "a change must not alter the unit's id or kind")
            if updated.origin != units[index].origin:
                raise InvalidRecord(
                    "unit", "a change must not alter the unit's origin: it says where it came from"
                )
            units[index] = updated
            self._write_units(initiative_id, kind, units)
            self._touch(initiative_id)
            return updated

    def replace_units(self, initiative_id: str, kind: str, units: Sequence[Unit]) -> None:
        _refuse_write_inside_a_change()
        path = self._layout.units_file(initiative_id, kind)
        with self._writing(initiative_id, path):
            record = self.get_initiative(initiative_id)
            self._refuse_a_foreign_import(record, units)
            self._write_units(initiative_id, kind, units)
            self._touch(initiative_id)

    # --- records, uploads, deletion -----------------------------------------------------------

    def read_records(self, initiative_id: str, name: str) -> JsonValue:
        path = self._layout.records_file(initiative_id, name)
        self.get_initiative(initiative_id)  # a missing initiative is an error, not "no records"
        return self._read_json(path, "records", name)

    def write_records(self, initiative_id: str, name: str, data: JsonValue) -> None:
        _refuse_write_inside_a_change()
        path = self._layout.records_file(initiative_id, name)
        with self._writing(initiative_id, path):
            self.get_initiative(initiative_id)
            self._write(path, data)
            self._touch(initiative_id)

    # --- runs (M3) ----------------------------------------------------------------------------

    def create_run(self, initiative_id: str) -> str:
        _refuse_write_inside_a_change()
        runs = self._layout.runs_dir(initiative_id)
        with self._writing(initiative_id, runs):
            self.get_initiative(initiative_id)
            number = max((int(run_id[4:]) for run_id in self._run_ids(runs)), default=0) + 1
            run_id = f"run-{number:04d}"
            folder = self._layout.run_dir(initiative_id, run_id)
            try:
                folder.mkdir(parents=True, exist_ok=False)
            except OSError as error:
                raise WriteFailed(
                    self._layout.display(folder),
                    error.strerror or type(error).__name__,
                    retryable=False,
                ) from None
            return run_id

    def list_runs(self, initiative_id: str) -> list[str]:
        runs = self._layout.runs_dir(initiative_id)
        self.get_initiative(initiative_id)  # a missing initiative is an error, not "no runs"
        return self._run_ids(runs)

    def _run_ids(self, runs: Path) -> list[str]:
        try:
            names = [entry.name for entry in runs.iterdir() if entry.is_dir()]
        except FileNotFoundError:
            return []
        except OSError as error:
            raise RecordUnreadable(
                self._layout.display(runs), error.strerror or type(error).__name__
            ) from None
        # By number, not as text: as text run-10000 would sort before run-9999.
        found = [name for name in names if RUN_ID_PATTERN.fullmatch(name)]
        return sorted(found, key=lambda name: int(name[4:]))

    def read_run_file(self, initiative_id: str, run_id: str, name: str) -> JsonValue:
        path = self._layout.run_file(initiative_id, check_run_id(run_id), check_run_file(name))
        self.get_initiative(initiative_id)
        return self._read_json(path, "run file", f"{run_id}/{name}")

    def write_run_file(
        self,
        initiative_id: str,
        run_id: str,
        name: str,
        data: JsonValue,
        *,
        touch: bool = False,
    ) -> None:
        _refuse_write_inside_a_change()
        path = self._layout.run_file(initiative_id, check_run_id(run_id), check_run_file(name))
        with self._writing(initiative_id, path):
            self.get_initiative(initiative_id)
            if not path.parent.is_dir():
                raise RecordNotFound("run", run_id)
            self._write(path, data)
            if touch:
                self._touch(initiative_id)

    def write_upload(
        self,
        initiative_id: str,
        filename: str,
        data: bytes | bytearray,
        *,
        subfolder: str | None = None,
    ) -> None:
        _refuse_write_inside_a_change()
        path = self._layout.upload_file(initiative_id, filename, subfolder)
        with self._writing(initiative_id, path):
            self.get_initiative(initiative_id)
            write_bytes_atomically(path, data, display=self._layout.display(path))
            self._touch(initiative_id)

    def read_upload(
        self, initiative_id: str, filename: str, *, subfolder: str | None = None
    ) -> bytes:
        path = self._layout.upload_file(initiative_id, filename, subfolder)
        self.get_initiative(initiative_id)  # a missing initiative is an error, not "no file"
        display = self._layout.display(path)
        with _lock_for(path):  # a reader never meets this process's own half-finished write
            try:
                return read_bytes(path, display=display)
            except FileNotFoundError:
                raise RecordNotFound("upload", filename) from None
            except OSError as error:
                raise RecordUnreadable(display, error.strerror or type(error).__name__) from None

    def read_cache(self, name: str) -> JsonValue | None:
        path = self._layout.cache_file(name)
        try:
            return self._read_json(path, "cache", name)
        except RecordNotFound, RecordUnreadable:
            return None

    def write_cache(self, name: str, data: JsonValue) -> None:
        _refuse_write_inside_a_change()
        path = self._layout.cache_file(name)
        with _lock_for(path):
            self._write(path, data)

    def list_uploads(self, initiative_id: str, *, subfolder: str | None = None) -> list[str]:
        folder = self._layout.uploads_dir(initiative_id, subfolder)
        self.get_initiative(initiative_id)  # a missing initiative is an error, not "no uploads"
        try:
            return sorted(entry.name for entry in folder.iterdir() if entry.is_file())
        except FileNotFoundError:
            return []
        except OSError as error:
            raise RecordUnreadable(
                self._layout.display(folder), error.strerror or type(error).__name__
            ) from None

    def change_marker(self, initiative_id: str) -> str:
        """Text that changes whenever any file of the initiative changes on disk (its path, size or
        modification time), including a hand edit that left updated_at alone. A derived view, such
        as the Home index, is kept only while this and updated_at both still match. It reads file
        information only, never file content. Raises RecordNotFound or RecordUnreadable."""
        directory = self._layout.initiative_dir(initiative_id)
        found: list[tuple[str, int, int]] = []

        def collect(folder: Path) -> None:
            with os.scandir(folder) as scan:
                for entry in sorted(scan, key=lambda item: item.name):
                    if entry.is_dir(follow_symlinks=False):
                        collect(Path(entry.path))
                        continue
                    info = entry.stat(follow_symlinks=False)
                    relative = Path(entry.path).relative_to(directory).as_posix()
                    found.append((relative, info.st_mtime_ns, info.st_size))

        try:
            collect(directory)
        except FileNotFoundError:
            raise RecordNotFound("initiative", initiative_id) from None
        except OSError as error:
            raise RecordUnreadable(
                self._layout.display(directory), error.strerror or type(error).__name__
            ) from None
        return hashlib.sha256(repr(found).encode("utf-8")).hexdigest()

    def delete_initiative(self, initiative_id: str) -> str | None:
        _refuse_write_inside_a_change()
        directory = self._layout.initiative_dir(initiative_id)
        with _lock_for(self._layout.initiative_file(initiative_id)):
            if not directory.is_dir():
                raise RecordNotFound("initiative", initiative_id)
            aside = self._move_aside(directory, initiative_id)
        # The initiative is already gone from every listing. What is left to do is clean-up, and
        # a file a scanner is holding open only delays it until the app next starts.
        if remove_tree_with_retries(aside):
            return None
        return self._layout.display(aside)

    def _move_aside(self, directory: Path, initiative_id: str) -> Path:
        """Move the folder to staging in one rename, so it is never listed half deleted."""
        display = self._layout.display(directory)
        try:
            staging = self._layout.staging_root()
            staging.mkdir(parents=True, exist_ok=True)
            aside = staging / f"removed-{initiative_id}-{secrets.token_hex(4)}"
            rename_with_retries(directory, aside)
        except PermissionError:
            raise DeleteFailed(
                display, "another program is holding a file in it open", retryable=True
            ) from None
        except OSError as error:
            raise DeleteFailed(
                display, error.strerror or type(error).__name__, retryable=False
            ) from None
        return aside
