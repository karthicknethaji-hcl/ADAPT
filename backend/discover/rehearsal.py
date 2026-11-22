"""The rehearsal of the extraction against the recorded SWIFT PTW registers (M6b; the M6
amendments of 22 Nov 2026). Pure: it compares what an extraction run stored with what the
reference initiative records, and says it in COUNTS and IDS only. No document text is read into a
report, printed or stored: a role is matched by its normalised name inside this module and only the
matched or missed ids leave it.

What it can say, and what it cannot:
- It says, per pipeline, whether a stated criterion was met or not met, and the numbers behind it.
  It never says a pipeline is "validated": the recorded registers are a comparison, not a target,
  and a count that agrees is not a meaning that agrees (spec 02 4.3, "Known limits").
- The criteria are [P] proposals, not agreed, and the report prints each beside its result so a
  reader can disagree with it:
  roles  at least ROLE_RECALL (80 %) of the register's roles are found by name;
  rules  every As-Is unit is accounted for (cited by a rule or listed as not a rule); the register
         records only the role rules, so the count is shown and not scored;
  RACI   every step has a row, and the Accountable roles of a row agree with the register's on at
         least ACCOUNTABLE_AGREEMENT (70 %) of the rows both have.
- Control-path rows of the register have no step, so they are counted and not compared.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

from pydantic import JsonValue

from ai.verifiers import norm
from repository.models import Unit

ROLE_RECALL: Final = 0.8
ACCOUNTABLE_AGREEMENT: Final = 0.7
MAX_IDS_SHOWN: Final = 30
MET: Final = "met"
NOT_MET: Final = "not met"
NOT_RUN: Final = "not run"


@dataclass(frozen=True)
class RegisterRow:
    """A row of the recorded matrix: its step (None for a control-path row) and its letters."""

    row_id: str
    step_id: str | None
    letters: frozenset[tuple[str, str]]


@dataclass(frozen=True)
class Register:
    """What the reference initiative records."""

    #: Normalised role name to role id.
    roles: Mapping[str, str]
    rules: int
    rows: Sequence[RegisterRow]


@dataclass(frozen=True)
class LiveRun:
    """What an extraction run stored, in the same terms (names are normalised by the caller)."""

    #: Role id to normalised name.
    roles: Mapping[str, str]
    rules: int
    units_not_accounted: int
    step_ids: Sequence[str]
    #: Step id to its (role id, letter) pairs, rejected letters left out.
    letters: Mapping[str, frozenset[tuple[str, str]]]
    stages_finished: Sequence[str] = field(default_factory=tuple)


@dataclass(frozen=True)
class PipelineResult:
    pipeline: str
    criterion: str
    result: str
    facts: Mapping[str, int | str]
    #: Ids only; capped for reading, with the full count in `facts`.
    ids: Mapping[str, Sequence[str]]


def _cap(ids: Sequence[str]) -> list[str]:
    return sorted(ids)[:MAX_IDS_SHOWN]


def key_of(name: str) -> str:
    """The form a role name is matched in. Never leaves this module in a report."""
    return norm(name)


def _text(unit: Unit, name: str) -> str | None:
    value = (unit.model_extra or {}).get(name)
    return value if isinstance(value, str) and value else None


def _counted(unit: Unit) -> bool:
    return unit.verification != "rejected" and unit.review != "rejected"


def register_from(
    roles: Sequence[Unit],
    rules: Sequence[Unit],
    cells: Sequence[Unit],
    rows: JsonValue | None,
) -> Register:
    """The register as the reference initiative records it: its roles, rules, letters and rows."""
    by_row: dict[str, set[tuple[str, str]]] = {}
    for cell in cells:
        row, role, letter = _text(cell, "row_id"), _text(cell, "role_id"), _text(cell, "letter")
        if row and role and letter and _counted(cell):
            by_row.setdefault(row, set()).add((role, letter))
    entries = rows if isinstance(rows, list) else []
    register_rows: list[RegisterRow] = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("id"), str):
            continue
        row_id = str(entry["id"])
        step = entry.get("step")
        is_step = entry.get("kind") != "cp" and isinstance(step, str) and bool(step)
        register_rows.append(
            RegisterRow(
                row_id=row_id,
                step_id=step if is_step and isinstance(step, str) else None,
                letters=frozenset(by_row.get(row_id, set())),
            )
        )
    return Register(
        roles={key_of(role.label): role.id for role in roles},
        rules=len(rules),
        rows=register_rows,
    )


def live_from(
    roles: Sequence[Unit],
    rules: Sequence[Unit],
    cells: Sequence[Unit],
    step_ids: Sequence[str],
    *,
    units_not_accounted: int,
    stages_finished: Sequence[str],
) -> LiveRun:
    """What an extraction run stored, in the terms `compare_*` reads."""
    letters: dict[str, set[tuple[str, str]]] = {step: set() for step in step_ids}
    for cell in cells:
        row, role, letter = _text(cell, "row_id"), _text(cell, "role_id"), _text(cell, "letter")
        if row is None or role is None or letter is None or not _counted(cell):
            continue
        step = row.removeprefix("RC-")
        if step in letters:
            letters[step].add((role, letter))
    return LiveRun(
        roles={role.id: key_of(role.label) for role in roles},
        rules=len(rules),
        units_not_accounted=units_not_accounted,
        step_ids=list(step_ids),
        letters={step: frozenset(pairs) for step, pairs in letters.items()},
        stages_finished=tuple(stages_finished),
    )


def compare_roles(register: Register, live: LiveRun) -> PipelineResult:
    live_keys = set(live.roles.values())
    found = {key: rid for key, rid in register.roles.items() if key in live_keys}
    missed = sorted(rid for key, rid in register.roles.items() if key not in live_keys)
    recall = len(found) / len(register.roles) if register.roles else 0.0
    done = "roles" in live.stages_finished
    met = done and bool(register.roles) and recall >= ROLE_RECALL
    return PipelineResult(
        pipeline="roles",
        criterion=f"at least {ROLE_RECALL:.0%} of the register's roles are found by name",
        result=MET if met else (NOT_MET if done else NOT_RUN),
        facts={
            "register_roles": len(register.roles),
            "live_roles": len(live.roles),
            "found_in_register": len(found),
            "missed_register_roles": len(missed),
            "live_roles_not_in_register": len(live_keys - set(register.roles)),
        },
        ids={"missed_register_role_ids": _cap(missed)},
    )


def compare_rules(register: Register, live: LiveRun) -> PipelineResult:
    done = "rules" in live.stages_finished
    met = done and live.units_not_accounted == 0
    return PipelineResult(
        pipeline="rules",
        criterion="every As-Is unit is cited by a rule or listed as not a rule",
        result=MET if met else (NOT_MET if done else NOT_RUN),
        facts={
            "live_rules": live.rules,
            "register_role_rules_for_information": register.rules,
            "units_not_accounted": live.units_not_accounted,
        },
        ids={},
    )


def _accountable(letters: frozenset[tuple[str, str]], to_key: Mapping[str, str]) -> frozenset[str]:
    return frozenset(to_key.get(role, role) for role, letter in letters if letter == "A")


def compare_raci(register: Register, live: LiveRun) -> PipelineResult:
    done = "raci" in live.stages_finished
    live_key = dict(live.roles)
    register_key = {rid: key for key, rid in register.roles.items()}
    # Both sides are put in the same terms: the normalised role name.
    register_rows = {r.step_id: r for r in register.rows if r.step_id is not None}
    comparable = [s for s in live.step_ids if s in register_rows]
    agree: list[str] = []
    disagree: list[str] = []
    exact = 0
    for step in comparable:
        theirs = _accountable(register_rows[step].letters, register_key)
        ours = _accountable(live.letters.get(step, frozenset()), live_key)
        (agree if theirs == ours else disagree).append(step)
        mine = {(live_key.get(role, role), letter) for role, letter in live.letters.get(step, ())}
        recorded = {
            (register_key.get(role, role), letter) for role, letter in register_rows[step].letters
        }
        exact += mine == recorded
    rate = len(agree) / len(comparable) if comparable else 0.0
    rows_for_every_step = all(step in live.letters for step in live.step_ids)
    met = done and rows_for_every_step and bool(comparable) and rate >= ACCOUNTABLE_AGREEMENT
    return PipelineResult(
        pipeline="raci",
        criterion=(
            f"every step has a row, and the Accountable roles agree with the register on at least "
            f"{ACCOUNTABLE_AGREEMENT:.0%} of the rows both have"
        ),
        result=MET if met else (NOT_MET if done else NOT_RUN),
        facts={
            "steps": len(live.step_ids),
            "register_rows": len(register.rows),
            "register_control_path_rows_not_compared": sum(
                1 for row in register.rows if row.step_id is None
            ),
            "rows_in_both": len(comparable),
            "accountable_agree": len(agree),
            "accountable_differ": len(disagree),
            "letters_agree_exactly": exact,
        },
        ids={"accountable_differ_step_ids": _cap(disagree)},
    )


def rehearse(register: Register, live: LiveRun) -> list[PipelineResult]:
    return [
        compare_roles(register, live),
        compare_rules(register, live),
        compare_raci(register, live),
    ]


def report(results: Sequence[PipelineResult]) -> str:
    """The report as text: counts and ids, the criterion beside each result, and the sentence that
    says what the result is not."""
    lines = ["Rehearsal against the recorded registers (counts and ids only)", ""]
    for item in results:
        lines.append(f"{item.pipeline}: criterion {item.result}")
        lines.append(f"  criterion (proposed, not agreed): {item.criterion}")
        lines.extend(f"  {name}: {value}" for name, value in item.facts.items())
        lines.extend(
            f"  {name}: {', '.join(ids) if ids else 'none'}" for name, ids in item.ids.items()
        )
        lines.append("")
    lines.append(
        "A criterion met is a count that agrees with the recorded register. It is not a "
        "validation, and it says nothing about whether a role, rule or letter means the "
        "right thing."
    )
    return "\n".join(lines)


__all__ = [
    "ACCOUNTABLE_AGREEMENT",
    "MET",
    "NOT_MET",
    "NOT_RUN",
    "ROLE_RECALL",
    "LiveRun",
    "PipelineResult",
    "Register",
    "RegisterRow",
    "compare_raci",
    "compare_roles",
    "compare_rules",
    "key_of",
    "live_from",
    "register_from",
    "rehearse",
    "report",
]
