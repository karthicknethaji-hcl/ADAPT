"""Verifiers for p12.refine_process proposals (M5; spec 05 DIS-13, DIS-17; M5 plan sections 2 (V2,
A5), 6).

A proposal is a change the model suggests and a person applies or discards; nothing here applies
one. These checks run on the proposal list after `schema_valid` has passed, so every field has
the type the schema gives it. They work on ids, names and stage order, never on meaning: a lane
that is in the list can still be the wrong lane. The limit is shown to the user.

A reason says "proposal N" (counted from 1) and the rule, and never repeats text a model wrote.

Decisions taken here, each [P] (a proposal, not agreed):
- [P] `op_fields_consistent`: `evidence_unit_id` is optional on add_flow (the prompt allows a flow
  with no unit) and on add_step (so the V2 rule can ask for one); `reason` is optional on every op
  and required, not blank, on add_step and reject_step; every other field must be null. An empty
  string is not null. An add_flow or remove_flow whose two ends are the same step is refused.
  An op that is not one of the seven is refused.
- [P] `label_unchanged` compares the labels of the map before and as it would be after the proposals
  are applied, because the schema has no field that carries a new label for an existing step. It
  catches an apply step that changes one; the schema check catches a field that is not allowed.
- [P] `flow_runs_left_to_right` reads the proposals in order. An add_flow to an earlier stage is
  refused. A reassign_stage is refused if it turns a flow that ran left to right (or within one
  stage) into one that runs to an earlier stage. A flow that was already backward and stays so is
  not this proposal's fault and is not reported. A step with no stage, or a stage not in the stage
  order, is not compared (`stage_in_list` holds the stage names). Stages are ordered by their
  position in `stage_order`.
- [P] Scope for a flow: both ends must be in scope. `refine_targets` lists every step id a proposal
  touches, both ends of a flow, so the existing `targets_within_scope` holds both; `step_parent_of`
  makes the flat map it needs. M4's use of that function is unchanged.
- [P] `refine_add_step_is_cited` (V2): an add_step needs an evidence unit that exists and is from an
  As-Is source, and its label must pass `label_is_substring_of_cited_unit` against that unit's text.
  Otherwise it is rejected, never repaired. A review finding of the label check is passed on as
  review. Under the v1 prompt every add_step fails this rule (it says an added step carries no
  quote); that is the plan's intent (V2, A5).
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Self

from pydantic import JsonValue

from ai.verifiers.findings import Finding
from ai.verifiers.refs import units_are_as_is_sources_only
from ai.verifiers.steps import label_is_substring_of_cited_unit

OPS: Final = (
    "reassign_lane",
    "reassign_stage",
    "add_flow",
    "remove_flow",
    "add_step",
    "reject_step",
    "add_comment",
)

_REQUIRED: Final[Mapping[str, frozenset[str]]] = {
    "reassign_lane": frozenset({"step_id", "to_lane"}),
    "reassign_stage": frozenset({"step_id", "to_stage"}),
    "add_flow": frozenset({"from_step_id", "to_step_id"}),
    "remove_flow": frozenset({"from_step_id", "to_step_id"}),
    "add_step": frozenset({"new_step", "reason"}),
    "reject_step": frozenset({"step_id", "reason"}),
    "add_comment": frozenset({"step_id", "comment"}),
}
_OPTIONAL: Final[Mapping[str, frozenset[str]]] = {
    "add_flow": frozenset({"evidence_unit_id", "reason"}),
    "add_step": frozenset({"evidence_unit_id"}),
}
_FIELDS: Final = (
    "step_id",
    "to_lane",
    "to_stage",
    "from_step_id",
    "to_step_id",
    "evidence_unit_id",
    "new_step",
    "comment",
    "reason",
)


@dataclass(frozen=True)
class NewStep:
    label: str
    lane: str
    stage: str | None = None


@dataclass(frozen=True)
class RefineOp:
    """One proposal of p12.refine_process, as the schema gives it."""

    op: str
    step_id: str | None = None
    to_lane: str | None = None
    to_stage: str | None = None
    from_step_id: str | None = None
    to_step_id: str | None = None
    evidence_unit_id: str | None = None
    new_step: NewStep | None = None
    comment: str | None = None
    reason: str | None = None

    @classmethod
    def from_mapping(cls, data: Mapping[str, JsonValue]) -> Self:
        """A proposal from its JSON object. Run `schema_valid` first: a field of the wrong type is
        read as null here, not repaired."""

        def text(key: str) -> str | None:
            value = data.get(key)
            return value if isinstance(value, str) else None

        raw = data.get("new_step")
        new_step: NewStep | None = None
        if isinstance(raw, dict):
            label, lane, stage = raw.get("label"), raw.get("lane"), raw.get("stage")
            if isinstance(label, str) and isinstance(lane, str):
                new_step = NewStep(label, lane, stage if isinstance(stage, str) else None)
        return cls(
            op=text("op") or "",
            step_id=text("step_id"),
            to_lane=text("to_lane"),
            to_stage=text("to_stage"),
            from_step_id=text("from_step_id"),
            to_step_id=text("to_step_id"),
            evidence_unit_id=text("evidence_unit_id"),
            new_step=new_step,
            comment=text("comment"),
            reason=text("reason"),
        )


def _ref(number: int) -> str:
    return f"proposal {number}"


# --- op_fields_consistent ------------------------------------------------------------------------


def _field_problems(op: RefineOp) -> list[str]:
    required = _REQUIRED[op.op]
    allowed = required | _OPTIONAL.get(op.op, frozenset()) | {"reason"}
    problems: list[str] = []
    for name in _FIELDS:
        value = getattr(op, name)
        if name in required:
            if value is None:
                problems.append(f"{op.op} needs {name}")
            elif isinstance(value, str) and not value.strip():
                problems.append(f"{op.op} needs {name}, which is blank")
            elif isinstance(value, NewStep) and not (value.label.strip() and value.lane.strip()):
                problems.append("add_step needs a new_step with a label and a lane")
        elif name in allowed:
            if isinstance(value, str) and not value.strip():
                problems.append(f"{name} is blank; it is a value or null")
        elif value is not None:
            problems.append(f"{op.op} must leave {name} null")
    joins_itself = op.from_step_id is not None and op.from_step_id == op.to_step_id
    if op.op in ("add_flow", "remove_flow") and joins_itself:
        problems.append(f"{op.op} joins a step to itself")
    return problems


def op_fields_consistent(ops: Sequence[RefineOp]) -> list[Finding]:
    """Each proposal carries exactly the fields its op needs and leaves every other field null."""
    found: list[Finding] = []
    for number, op in enumerate(ops, start=1):
        if op.op not in _REQUIRED:
            found.append(
                Finding(
                    "op_fields_consistent",
                    "the op is not one of the seven the prompt allows",
                    _ref(number),
                )
            )
            continue
        found.extend(
            Finding("op_fields_consistent", problem, _ref(number))
            for problem in _field_problems(op)
        )
    return found


# --- label_unchanged -----------------------------------------------------------------------------


def label_unchanged(before: Mapping[str, str], after: Mapping[str, str]) -> list[Finding]:
    """No step that is on the map both before and after the proposals has a different label: a
    proposal changes lane, stage, flow, status or comment, never the source's exact words. A step in
    only one of the two is not this check's concern (a step added or rejected)."""
    return [
        Finding(
            "label_unchanged",
            "the step's label would change; a label is the source's exact words and is never "
            "changed by a proposal",
            step_id,
        )
        for step_id, label in before.items()
        if step_id in after and after[step_id] != label
    ]


# --- evidence_unit_exists_if_present -------------------------------------------------------------


def evidence_unit_exists_if_present(
    ops: Sequence[RefineOp],
    unit_source: Mapping[str, str],
    source_role: Mapping[str, str],
) -> list[Finding]:
    """A unit a proposal cites exists and comes from an As-Is source. A proposal that cites none
    passes: the unit is optional (a flow with no unit is labelled as added by the user)."""
    found: list[Finding] = []
    for number, op in enumerate(ops, start=1):
        if op.evidence_unit_id is None:
            continue
        found.extend(
            Finding("evidence_unit_exists_if_present", finding.reason, finding.unit_ref)
            for finding in units_are_as_is_sources_only(
                [(_ref(number), op.evidence_unit_id)], unit_source, source_role
            )
        )
    return found


# --- scope ---------------------------------------------------------------------------------------


def refine_targets(ops: Sequence[RefineOp]) -> list[str]:
    """Every step id the proposals touch, once each, in the order met: the step of a step op, and
    both ends of a flow. Pass it to `targets_within_scope` with `step_parent_of`, so a flow with one
    end outside the scope is caught. An add_step touches no existing step."""
    targets: list[str] = []
    for op in ops:
        for step_id in (op.step_id, op.from_step_id, op.to_step_id):
            if step_id is not None and step_id not in targets:
                targets.append(step_id)
    return targets


def step_parent_of(step_ids: Collection[str]) -> dict[str, str | None]:
    """The map `targets_within_scope` needs for steps: every step id as a key, with no parent."""
    return {step_id: None for step_id in step_ids}


# --- flow_runs_left_to_right ---------------------------------------------------------------------


def flow_runs_left_to_right(
    ops: Sequence[RefineOp],
    step_stage: Mapping[str, str | None],
    stage_order: Sequence[str],
    flows: Collection[tuple[str, str]],
) -> list[Finding]:
    """No proposal makes a flow run to an earlier stage. `step_stage` is each step's stage name
    (None for none), `stage_order` the stage names left to right, `flows` the existing flows as
    (from step, to step)."""
    position: dict[str, int] = {}
    for index, name in enumerate(stage_order):
        position.setdefault(name, index)
    stage = dict(step_stage)
    current = set(flows)

    def backward(origin: str, target: str, stages: Mapping[str, str | None]) -> bool:
        left, right = stages.get(origin), stages.get(target)
        if left is None or right is None or left not in position or right not in position:
            return False
        return position[right] < position[left]

    found: list[Finding] = []
    for number, op in enumerate(ops, start=1):
        if op.op == "add_flow" and op.from_step_id is not None and op.to_step_id is not None:
            current.add((op.from_step_id, op.to_step_id))
            if backward(op.from_step_id, op.to_step_id, stage):
                found.append(
                    Finding(
                        "flow_runs_left_to_right",
                        "the flow would run from a later stage to an earlier one",
                        _ref(number),
                    )
                )
        elif op.op == "remove_flow" and op.from_step_id is not None and op.to_step_id is not None:
            current.discard((op.from_step_id, op.to_step_id))
        elif op.op == "reassign_stage" and op.step_id is not None and op.to_stage is not None:
            moved = {**stage, op.step_id: op.to_stage}
            broken = [
                (origin, target)
                for origin, target in sorted(current)
                if op.step_id in (origin, target)
                and backward(origin, target, moved)
                and not backward(origin, target, stage)
            ]
            stage = moved
            if broken:
                found.append(
                    Finding(
                        "flow_runs_left_to_right",
                        f"moving the step would make {len(broken)} flow(s) run from a later stage "
                        "to an earlier one",
                        _ref(number),
                    )
                )
    return found


# --- refine_add_step_is_cited (V2) ---------------------------------------------------------------


def refine_add_step_is_cited(
    ops: Sequence[RefineOp],
    unit_source: Mapping[str, str],
    source_role: Mapping[str, str],
    unit_texts: Mapping[str, str],
) -> list[Finding]:
    """An added step is valid only if it cites an existing As-Is evidence unit and its label is
    exact words from that unit (`label_is_substring_of_cited_unit`). Otherwise it is rejected, never
    repaired."""
    found: list[Finding] = []

    def reject(ref: str, reason: str) -> None:
        found.append(Finding("refine_add_step_is_cited", reason, ref))

    for number, op in enumerate(ops, start=1):
        if op.op != "add_step":
            continue
        ref = _ref(number)
        unit_id = op.evidence_unit_id
        if unit_id is None:
            reject(ref, "an added step must cite an existing As-Is evidence unit and cites none")
            continue
        problems = units_are_as_is_sources_only([(ref, unit_id)], unit_source, source_role)
        if problems:
            for problem in problems:
                reject(ref, problem.reason)
            continue
        if unit_id not in unit_texts:
            reject(ref, "the text of the cited unit is not available to check the label against")
            continue
        if op.new_step is None:
            reject(ref, "an added step has no new_step to check")
            continue
        found.extend(
            Finding(
                "refine_add_step_is_cited",
                f"the new step's label: {finding.reason}",
                ref,
                finding.action,
            )
            for finding in label_is_substring_of_cited_unit(
                op.new_step.label, [unit_texts[unit_id]], unit_ref=ref
            )
        )
    return found
