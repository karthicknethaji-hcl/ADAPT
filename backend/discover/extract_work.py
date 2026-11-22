"""What the stages of the extraction run share (M6b; spec 05 DIS-20 to DIS-30; the amendments to the
M6 plan, 22 Nov 2026).

The run is its own pipeline, P-08, "Extract Roles, Rules and RACI". It reads what the analysis
stored (the As-Is evidence units, the lanes and the steps) and adds roles, rules and RACI letters.
It never changes what the analysis made (stages 2 and 5 are not touched).

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A verified role or rule is stored as a unit. A role or a rule that failed its verifier is not
  stored: it is listed in the run's result with its temporary id and the rule it broke, and the
  Roles tab never shows it. A RACI letter that failed is stored, as rejected, because the matrix
  already draws a rejected letter and says so (FND-11).
- [P] Real ids are given by code, in the order the model returned the items, and a rejected item
  keeps the id it was given: RL-01 for roles, BR-01 for rules, SG-01 for signature lines, RC-<step>
  for a RACI row.
- [P] A stored unit's confidence is derived by rule and says so (`confidence_source: "rule"`): High,
  or Low when every unit it rests on was read from an image that no person has checked. The prompts
  return no confidence for a role, a rule or a Stated letter. An Inferred letter keeps the model's
  confidence, lowered to Low by the same rule.
- [P] Each stage stores what it verified as soon as it has it, so a failure later in the run keeps
  it, and a Retry runs only the stages that have not finished.
"""

from dataclasses import dataclass, field
from typing import Final

from pydantic import JsonValue

from ai.runs import RunContext
from discover.asks import FailedAsk
from discover.assemble import creator
from repository.models import Unit

PIPELINE_ID: Final = "P-08"

PROMPT_ROLES: Final = "p08.extract_roles"
PROMPT_RULES: Final = "p08.extract_rules"
PROMPT_RACI: Final = "p08.assign_raci"

STAGE_ROLES: Final = "Finding the roles"
STAGE_RULES: Final = "Extracting the rules"
STAGE_RACI: Final = "Assigning RACI letters"
STAGE_NAMES: Final = (STAGE_ROLES, STAGE_RULES, STAGE_RACI)

MAX_TOKENS_ROLES: Final = 16000
MAX_TOKENS_RULES: Final = 32000
MAX_TOKENS_RACI: Final = 32000

NOT_STATED: Final = "Not stated in source"

KIND_ROLE: Final = "role"
KIND_RESPONSIBILITY: Final = "responsibility"
KIND_AUTHORITY: Final = "authority"
KIND_SIGNATURE: Final = "signature_line"
KIND_RULE: Final = "rule"
KIND_CELL: Final = "raci_cell"
ROWS_RECORD: Final = "raci_rows"


@dataclass
class ExtractWork:
    """The state one extraction run hands from stage to stage."""

    kept_roles: int = 0
    kept_rules: int = 0
    kept_cells: int = 0
    #: The evidence units the run reads: As-Is, not rejected, in stored order.
    units: list[Unit] = field(default_factory=list)
    #: The verified roles of this or an earlier run, in id order.
    roles: list[Unit] = field(default_factory=list)
    #: The signature lines stored with them.
    signatures: list[Unit] = field(default_factory=list)
    #: The steps the matrix has a row for: not rejected, in stored order.
    steps: list[Unit] = field(default_factory=list)
    parameters: dict[str, JsonValue] = field(default_factory=dict)
    failed_asks: list[dict[str, JsonValue]] = field(default_factory=list)
    sections: dict[str, JsonValue] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def kept(self) -> int:
        return self.kept_roles + self.kept_rules + self.kept_cells

    def result(self) -> dict[str, JsonValue]:
        data: dict[str, JsonValue] = {
            "parameters": dict(self.parameters),
            "failed_asks": list(self.failed_asks),
            "kept": {
                "roles": self.kept_roles,
                "rules": self.kept_rules,
                "cells": self.kept_cells,
            },
            "notes": list(self.notes),
        }
        data.update(self.sections)
        return data

    def keep(self, ctx: RunContext) -> None:
        """Write result.json now, so a later failure or Cancel keeps it."""
        ctx.keep_result(self.result(), units=self.kept)

    def record_failures(self, failed: list[FailedAsk]) -> None:
        """The asks that were thrown away go on the run: by call and temporary id, with the rule."""
        for item in failed:
            self.failed_asks.append(
                {
                    "call": item.call,
                    "unit": item.unit,
                    "temp_ids": list(item.temp_ids),
                    "rule": item.rule,
                    "detail": item.detail,
                }
            )
        failed.clear()


def created_by(prompt_id: str, version: int) -> str:
    return creator(prompt_id, version)


__all__ = [
    "KIND_AUTHORITY",
    "KIND_CELL",
    "KIND_RESPONSIBILITY",
    "KIND_ROLE",
    "KIND_RULE",
    "KIND_SIGNATURE",
    "MAX_TOKENS_RACI",
    "MAX_TOKENS_ROLES",
    "MAX_TOKENS_RULES",
    "NOT_STATED",
    "PIPELINE_ID",
    "PROMPT_RACI",
    "PROMPT_ROLES",
    "PROMPT_RULES",
    "ROWS_RECORD",
    "STAGE_NAMES",
    "STAGE_RACI",
    "STAGE_ROLES",
    "STAGE_RULES",
    "ExtractWork",
    "created_by",
]
