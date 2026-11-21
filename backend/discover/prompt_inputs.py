"""What each prompt is given, built from stored records (M5 plan sections 2 V6 and 3).

Document text goes to the model as delimited data: the prompt loader writes every input as JSON with
< and > escaped, and refuses an input that holds the closing tag of one of the prompt's own blocks.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The sources table carries the source id, the file name, the role, and the issue and the
  precedence rank as "Not provided": no issue or rank is collected in this version (plan V6), so the
  model is told so and is never given one to invent.
- [P] The later stages (stages and lanes, steps, linking, open items) receive the units that are not
  rejected. The first three of them receive only units from sources whose role is As-Is; linking
  uses the same set; open items read units of every role (a Target unit may be one side of a
  difference, and the prompt says so).
- [P] A unit is given to a model as id, source_id, location, quote, kind (the model's own word, kept
  as `statement_kind`), subject and, for the stage and step prompts, variant.
"""

from collections.abc import Mapping, Sequence

from pydantic import JsonValue

from ai.prompt_loader import json_input
from ai.runs.models import RunFailed
from discover.models import SourceRecord
from discover.work import ALL_UNITS_MAX_INPUT_CHARS, NOT_PROVIDED
from repository.models import Unit

AS_IS = "As-Is"


def sources_table(sources: Sequence[SourceRecord], *, as_is_only: bool = False) -> str:
    """The sources as the prompts' `sources_table`."""
    rows: list[JsonValue] = [
        {
            "id": source.id,
            "file": source.file_name,
            "role": source.role,
            "issue": NOT_PROVIDED,
            "precedence": NOT_PROVIDED,
        }
        for source in sources
        if not as_is_only or source.role == AS_IS
    ]
    return json_input(rows)


def statement_kind(unit: Unit) -> str | None:
    value = (unit.model_extra or {}).get("statement_kind")
    return value if isinstance(value, str) else None


def extra_text(unit: Unit, name: str) -> str | None:
    value = (unit.model_extra or {}).get(name)
    return value if isinstance(value, str) else None


def usable_units(
    units: Sequence[Unit], roles: Mapping[str, str], *, as_is_only: bool
) -> list[Unit]:
    """The units a later stage may use: not rejected, and (when asked) from As-Is sources."""
    return [
        unit
        for unit in units
        if unit.verification != "rejected"
        and (not as_is_only or roles.get(unit.source_id) == AS_IS)
    ]


def unit_payload(unit: Unit, *, with_variant: bool) -> dict[str, JsonValue]:
    data: dict[str, JsonValue] = {
        "id": unit.id,
        "source_id": unit.source_id,
        "location": unit.location,
        "quote": unit.excerpt,
        "kind": statement_kind(unit),
        "subject": extra_text(unit, "subject"),
    }
    if with_variant:
        data["variant"] = extra_text(unit, "variant")
    return data


def units_json(units: Sequence[Unit], *, with_variant: bool) -> str:
    return json_input([unit_payload(unit, with_variant=with_variant) for unit in units])


def check_size(label: str, *texts: str) -> None:
    """The later stages send everything in one call and are not split (plan 3b). A set too large
    fails the run with a named reason and nothing is sent."""
    size = sum(len(text) for text in texts)
    if size > ALL_UNITS_MAX_INPUT_CHARS:
        raise RunFailed(
            "input_too_large",
            f"The input for {label} is {size} characters, more than the "
            f"{ALL_UNITS_MAX_INPUT_CHARS} that one call is given, and the later stages are not "
            "split in this version. Nothing was sent for it.",
        )


__all__ = [
    "AS_IS",
    "check_size",
    "extra_text",
    "sources_table",
    "statement_kind",
    "unit_payload",
    "units_json",
    "usable_units",
]
