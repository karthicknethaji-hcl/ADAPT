"""Where Frame keeps its map, versions and change log (spec 04 5.4; M4 plan section 4).

Files are structural record files under the initiative (`records/<name>.json`), written atomically
by the repository. The reference initiative's own `capability_nodes` are NEVER changed: until a
person edits or confirms the reference map, it is read through an adapter into the same shapes, and
the first change copies it into `capability_map` (copy on write, spec 10 REF-09 and R4: a change is
an edit on top of the loaded data, which stays as loaded).

Reading a missing file is "no map yet", not an error. A file that exists and does not fit its shape
is RecordUnreadable and is left as it was.
"""

from collections.abc import Sequence
from typing import Final

from pydantic import JsonValue, TypeAdapter, ValidationError

from frame.models import (
    CapabilityMap,
    CapabilityNode,
    MapChange,
    MapMode,
    NodeSource,
    VersionRecord,
    to_level,
)
from repository.errors import RecordNotFound, RecordUnreadable
from repository.interface import Repository
from repository.models import NOT_RECORDED

MAP_FILE: Final = "capability_map"
VERSIONS_FILE: Final = "map_versions"
CHANGES_FILE: Final = "map_changes"
REFERENCE_NODES_FILE: Final = "capability_nodes"

_VERSIONS: Final = TypeAdapter(list[VersionRecord])
_CHANGES: Final = TypeAdapter(list[MapChange])


def reference_map(raw: JsonValue, mode: MapMode = "reference") -> CapabilityMap | None:
    """The reference initiative's loaded nodes as a supplied map, or None when there are none.

    The loaded records hold level 0 (the wrapper outside the model, kept as the initiative's top
    label) and levels 1 to 4. The map is levels 1 to 4. Each node is basis Stated and provenance
    Manual (spec 04 FRM-08, the M2 ruling), status and origin supplied, and has no reason of its
    own, which the screen words "Not recorded" (FND-06). The map has no version number until it is
    confirmed (spec 10 5.4)."""
    if not isinstance(raw, list) or not raw:
        return None
    levels: dict[str, int] = {}
    for entry in raw:
        if isinstance(entry, dict) and isinstance(entry.get("id"), str):
            level = entry.get("lv")
            if isinstance(level, int) and not isinstance(level, bool):
                levels[str(entry["id"])] = level
    nodes: list[CapabilityNode] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        node_id, level, raw_name = entry.get("id"), entry.get("lv"), entry.get("name")
        if not isinstance(node_id, str):
            continue
        # A node the file gives no name is "Not recorded", never an empty string or an invented one.
        name = raw_name if isinstance(raw_name, str) and raw_name.strip() else NOT_RECORDED
        node_level = to_level(level)
        if node_level is None:
            continue  # level 0 is the wrapper; anything else is not a capability
        parent = entry.get("p")
        parent_id = parent if isinstance(parent, str) and levels.get(parent, 0) >= 1 else None
        nodes.append(
            CapabilityNode(
                id=node_id,
                level=node_level,
                name=name,
                parent_id=parent_id,
                why=None,
                status="supplied",
                origin="supplied",
                basis="Stated",
                provenance="Manual",
                verification="Not recorded",
                source=NodeSource(kind="reference", ref="reference data"),
            )
        )
    # A map whose only record is the wrapper has zero capabilities: a recorded zero, not "no map".
    return CapabilityMap(version=None, state="draft", mode=mode, nodes=nodes)


class MapStore:
    def __init__(self, repository: Repository) -> None:
        self._repository = repository

    # --- the map ------------------------------------------------------------------------------

    def read_stored(self, initiative_id: str) -> CapabilityMap | None:
        """Only the map Frame wrote, or None."""
        raw = self._read(initiative_id, MAP_FILE)
        if raw is None:
            return None
        return self._parse(CapabilityMap, raw, MAP_FILE, initiative_id)

    def read_map(self, initiative_id: str) -> CapabilityMap | None:
        """The map to show: the one Frame wrote, else the loaded nodes of the reference initiative
        (or of a synthetic one) through the adapter, else None."""
        stored = self.read_stored(initiative_id)
        if stored is not None:
            return stored
        record = self._repository.get_initiative(initiative_id)
        return reference_map(
            self._read(initiative_id, REFERENCE_NODES_FILE),
            "reference" if record.reference else "imported",
        )

    def write_map(self, initiative_id: str, capability_map: CapabilityMap) -> None:
        self._repository.write_records(
            initiative_id, MAP_FILE, capability_map.model_dump(mode="json")
        )

    # --- versions and changes -----------------------------------------------------------------

    def read_versions(self, initiative_id: str) -> list[VersionRecord]:
        raw = self._read(initiative_id, VERSIONS_FILE)
        if raw is None:
            return []
        return self._parse_list(_VERSIONS, raw, VERSIONS_FILE, initiative_id)

    def append_version(self, initiative_id: str, record: VersionRecord) -> None:
        """Add a version record. One record per version label: a record written again for the same
        label replaces the earlier one, so a retry after a failed write leaves one record."""
        records = [
            *[item for item in self.read_versions(initiative_id) if item.version != record.version],
            record,
        ]
        self._repository.write_records(
            initiative_id, VERSIONS_FILE, [item.model_dump(mode="json") for item in records]
        )

    def remove_version(self, initiative_id: str, version: str) -> None:
        """Take back the record of a version whose confirmation did not complete."""
        records = [item for item in self.read_versions(initiative_id) if item.version != version]
        self._repository.write_records(
            initiative_id, VERSIONS_FILE, [item.model_dump(mode="json") for item in records]
        )

    def read_changes(self, initiative_id: str) -> list[MapChange]:
        raw = self._read(initiative_id, CHANGES_FILE)
        if raw is None:
            return []
        return self._parse_list(_CHANGES, raw, CHANGES_FILE, initiative_id)

    def append_changes(self, initiative_id: str, changes: Sequence[MapChange]) -> None:
        records = [*self.read_changes(initiative_id), *changes]
        self._repository.write_records(
            initiative_id, CHANGES_FILE, [item.model_dump(mode="json") for item in records]
        )

    # --- reading ------------------------------------------------------------------------------

    def _read(self, initiative_id: str, name: str) -> JsonValue | None:
        try:
            return self._repository.read_records(initiative_id, name)
        except RecordNotFound as error:
            if error.what == "initiative":
                raise
            return None

    @staticmethod
    def _parse[T: CapabilityMap](
        model: type[T], raw: JsonValue, name: str, initiative_id: str
    ) -> T:
        try:
            return model.model_validate(raw)
        except ValidationError:
            raise RecordUnreadable(
                f"{initiative_id}/records/{name}.json",
                "its content does not fit the expected shape",
            ) from None

    @staticmethod
    def _parse_list[T](
        adapter: TypeAdapter[list[T]], raw: JsonValue, name: str, initiative_id: str
    ) -> list[T]:
        if not isinstance(raw, list):
            raise RecordUnreadable(f"{initiative_id}/records/{name}.json", "it is not a list")
        try:
            return adapter.validate_python(raw)
        except ValidationError:
            raise RecordUnreadable(
                f"{initiative_id}/records/{name}.json", "an entry does not fit the expected shape"
            ) from None
