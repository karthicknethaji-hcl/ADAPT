"""A DiscoverStore that keeps the target documents' reading apart from Discover's (M7 amendment D).

Discover's two reading stages (`read_documents` and `extract_units`) are written against a
`DiscoverStore`. The target documents go through the very same stages, but what they store must not
land in the as-is records. This store renames, and nothing else:

    page_text         -> target_page_text
    discover_state    -> target_state
    discover_versions -> target_versions   (never written, so a target read is never "frozen")
    evidence_unit     -> target_unit

So M5's code runs unchanged, Discover's files are not touched, and the as-is fingerprint, the
reference totals (R3 = 311) and every M5 and M6 read stay exactly as they were.
"""

from collections.abc import Sequence
from typing import Final

from pydantic import JsonValue, TypeAdapter

from design.models import KIND_TARGET_UNIT
from discover.stores import KIND_EVIDENCE, DiscoverStore
from repository.models import Unit

_RECORD_NAMES: Final = {
    "page_text": "target_page_text",
    "discover_state": "target_state",
    "discover_versions": "target_versions",
}


def _kind(kind: str) -> str:
    return KIND_TARGET_UNIT if kind == KIND_EVIDENCE else kind


class TargetStore(DiscoverStore):
    """The Discover store, writing to the target-document files."""

    def _raw(self, initiative_id: str, name: str) -> JsonValue | None:
        return super()._raw(initiative_id, _RECORD_NAMES.get(name, name))

    def _write[T](self, initiative_id: str, name: str, adapter: TypeAdapter[T], value: T) -> None:
        super()._write(initiative_id, _RECORD_NAMES.get(name, name), adapter, value)

    def units(self, initiative_id: str, kind: str) -> list[Unit]:
        return super().units(initiative_id, _kind(kind))

    def replace_units(self, initiative_id: str, kind: str, units: Sequence[Unit]) -> None:
        """Store the units under the target kind. A unit Discover's stage made says its kind is
        `evidence_unit`; here it is kept as a `target_unit`, which is what it is."""
        wanted = _kind(kind)
        kept = [
            unit if unit.kind == wanted else Unit.from_json({**unit.to_json(), "kind": wanted})
            for unit in units
        ]
        super().replace_units(initiative_id, wanted, kept)


__all__ = ["TargetStore"]
