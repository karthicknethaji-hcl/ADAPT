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
STAGE_BATCHES: Final = "Extracting rules and RACI"
STAGE_NAMES: Final = (STAGE_ROLES, STAGE_BATCHES)

MAX_TOKENS_ROLES: Final = 16000
# The roles are asked in parts (23 Nov 2026): one call over about 1,600 units wanted more than the
# 32,000 tokens a reply may have, because every role cites each unit that supports it. A part of
# a part that is still cut off is split in two by the batch engine, down to the floor. The parts
# are joined by `roles_merge.py`.
# 23 Nov 2026 (call log of a 1,762-unit run): parts of 200 gave 9,000 to 16,000 tokens, and two of
# 13 were cut off at 16,000 after 92 and 103 seconds, so the part is 100 units (5,000 to 8,000).
ROLES_BATCH_UNITS: Final = 100
ROLES_FLOOR: Final = 10
#: The output limit of one call of the batch stage. A reply that does not fit is not asked again
#: with a bigger limit; the engine splits the batch (batching.py).
MAX_TOKENS_BATCH: Final = 20000
# How the batch stage cuts its work, in items per call. Measured once on a live 841-unit document
# (22 Nov 2026, scripts/eval/measure_rules_call.py): a rule costs about 480 output tokens and a
# dense stretch gives 1.4 rules per unit, so 16 units is about 11,000 tokens, half the limit. The
# engine splits a part that is cut off, so a size that is too big costs a call, not the run.
RULES_BATCH_UNITS: Final = 16
RULES_FLOOR: Final = 4
CAREFUL_RULES_UNITS: Final = 6
RACI_BATCH_STEPS: Final = 12
RACI_FLOOR: Final = 1
CAREFUL_RACI_STEPS: Final = 4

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
    "CAREFUL_RACI_STEPS",
    "CAREFUL_RULES_UNITS",
    "MAX_TOKENS_BATCH",
    "MAX_TOKENS_ROLES",
    "NOT_STATED",
    "PIPELINE_ID",
    "PROMPT_RACI",
    "PROMPT_ROLES",
    "PROMPT_RULES",
    "ROWS_RECORD",
    "RACI_BATCH_STEPS",
    "RACI_FLOOR",
    "ROLES_BATCH_UNITS",
    "ROLES_FLOOR",
    "RULES_BATCH_UNITS",
    "RULES_FLOOR",
    "STAGE_BATCHES",
    "STAGE_NAMES",
    "STAGE_ROLES",
    "ExtractWork",
    "created_by",
]
