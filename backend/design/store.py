"""Where Design and validate keeps its records (see `design.models`). Every write is one atomic
repository write. A read-modify-write takes the initiative's one shared lock, the same one Discover
and the findings tabs take, so a person's change and a run's write cannot lose each other."""

from collections.abc import Callable, Sequence
from typing import Final

from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError

from design.models import (
    KIND_QUESTION,
    KIND_REQUIREMENT,
    RECORD_STATE,
    RECORD_TARGET,
    RECORD_VERSIONS,
    DesignState,
    DesignTargetFile,
    DesignVersionsFile,
)
from discover.locks import initiative_lock
from repository.errors import RecordNotFound, RecordUnreadable
from repository.interface import Repository
from repository.models import Unit

_TARGET: Final = TypeAdapter(DesignTargetFile)
_STATE: Final = TypeAdapter(DesignState)
_VERSIONS: Final = TypeAdapter(DesignVersionsFile)


class DesignStore:
    def __init__(self, repository: Repository) -> None:
        self._repository = repository

    # --- plumbing -----------------------------------------------------------------------------

    def _raw(self, initiative_id: str, name: str) -> JsonValue | None:
        try:
            return self._repository.read_records(initiative_id, name)
        except RecordNotFound as error:
            if error.what == "initiative":
                raise
            return None

    def _read[T: BaseModel](
        self, initiative_id: str, name: str, adapter: TypeAdapter[T], empty: T
    ) -> T:
        raw = self._raw(initiative_id, name)
        if raw is None:
            return empty
        try:
            return adapter.validate_python(raw)
        except ValidationError:
            raise RecordUnreadable(
                f"{initiative_id}/records/{name}.json",
                "its content does not fit the expected shape",
            ) from None

    def _write[T: BaseModel](
        self, initiative_id: str, name: str, adapter: TypeAdapter[T], value: T
    ) -> None:
        self._repository.write_records(initiative_id, name, adapter.dump_python(value, mode="json"))

    # --- the target ---------------------------------------------------------------------------

    def read_target(self, initiative_id: str) -> DesignTargetFile:
        return self._read(initiative_id, RECORD_TARGET, _TARGET, DesignTargetFile())

    def write_target(self, initiative_id: str, value: DesignTargetFile) -> None:
        self._write(initiative_id, RECORD_TARGET, _TARGET, value)

    # --- the state ----------------------------------------------------------------------------

    def read_state(self, initiative_id: str) -> DesignState:
        return self._read(initiative_id, RECORD_STATE, _STATE, DesignState())

    def update_state(
        self, initiative_id: str, change: Callable[[DesignState], DesignState]
    ) -> DesignState:
        with initiative_lock(initiative_id):
            updated = change(self.read_state(initiative_id))
            self._write(initiative_id, RECORD_STATE, _STATE, updated)
            return updated

    # --- versions -----------------------------------------------------------------------------

    def read_versions(self, initiative_id: str) -> DesignVersionsFile:
        return self._read(initiative_id, RECORD_VERSIONS, _VERSIONS, DesignVersionsFile())

    def write_versions(self, initiative_id: str, value: DesignVersionsFile) -> None:
        """One atomic write: the records and the open draft change together or not at all."""
        self._write(initiative_id, RECORD_VERSIONS, _VERSIONS, value)

    def write_record(self, initiative_id: str, name: str, data: JsonValue) -> None:
        """Write one of this package's own records as given (the suggestions)."""
        self._repository.write_records(initiative_id, name, data)

    # --- units --------------------------------------------------------------------------------

    def requirements(self, initiative_id: str) -> list[Unit]:
        return self._repository.list_units(initiative_id, KIND_REQUIREMENT)

    def replace_requirements(self, initiative_id: str, units: Sequence[Unit]) -> None:
        self._repository.replace_units(initiative_id, KIND_REQUIREMENT, units)

    def questions(self, initiative_id: str) -> list[Unit]:
        return self._repository.list_units(initiative_id, KIND_QUESTION)

    def replace_questions(self, initiative_id: str, units: Sequence[Unit]) -> None:
        self._repository.replace_units(initiative_id, KIND_QUESTION, units)


__all__ = ["DesignStore"]
