"""What the batch stage of the extraction has done, kept between runs (M6b; AIS-12,
AIS-13).

`records/extract_progress.json` holds the ids of the evidence units the rules were asked for, the
ids of the steps the RACI letters were asked for, and the units and steps the engine gave up on with
the reason. A Retry reads it and asks only for what is left; a run that gave up on something makes
the next one careful (one call at a time, smaller parts).

A file written by an earlier version of the stage has no `version` and is read as empty, so the
stage starts clean (`RulesJob.start_clean`, `RaciJob.start_clean`).
"""

from dataclasses import dataclass, field
from typing import Final

from pydantic import JsonValue

from discover.work import Environment
from repository.errors import RecordNotFound

PROGRESS_RECORD: Final = "extract_progress"
VERSION: Final = 2


@dataclass
class Progress:
    rules_processed: set[str] = field(default_factory=set)
    raci_processed: set[str] = field(default_factory=set)
    #: Unit id (rules) or step id (RACI) to the reason the engine gave up on it.
    rules_unprocessed: dict[str, str] = field(default_factory=dict)
    raci_unprocessed: dict[str, str] = field(default_factory=dict)

    @property
    def careful(self) -> bool:
        """An earlier run gave up on something: this one is careful (one call at a time)."""
        return bool(self.rules_unprocessed or self.raci_unprocessed)

    @classmethod
    def read(cls, env: Environment) -> Progress:
        try:
            raw = env.repository.read_records(env.initiative_id, PROGRESS_RECORD)
        except RecordNotFound as error:
            if error.what == "initiative":
                raise
            return cls()
        if not isinstance(raw, dict) or raw.get("version") != VERSION:
            return cls()

        def ids(key: str) -> set[str]:
            value = raw.get(key)
            return {i for i in value if isinstance(i, str)} if isinstance(value, list) else set()

        def reasons(key: str) -> dict[str, str]:
            value = raw.get(key)
            if not isinstance(value, dict):
                return {}
            return {k: v for k, v in value.items() if isinstance(v, str)}

        return cls(
            ids("rules_processed"),
            ids("raci_processed"),
            reasons("rules_unprocessed"),
            reasons("raci_unprocessed"),
        )

    def write(self, env: Environment) -> None:
        data: dict[str, JsonValue] = {
            "version": VERSION,
            "rules_processed": [*sorted(self.rules_processed)],
            "raci_processed": [*sorted(self.raci_processed)],
            "rules_unprocessed": dict(sorted(self.rules_unprocessed.items())),
            "raci_unprocessed": dict(sorted(self.raci_unprocessed.items())),
        }
        env.repository.write_records(env.initiative_id, PROGRESS_RECORD, data)


__all__ = ["PROGRESS_RECORD", "Progress"]
