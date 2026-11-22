"""Stage 3 of the extraction run, "Assigning RACI letters" (M6b; spec 05 DIS-21 to DIS-23; prompt
p08.assign_raci).

One call carries every As-Is evidence unit, the steps of the process map that were not rejected,
the roles and the signature lines. The reply is checked as a whole (schema, one row for every step
and for no other, a letter given twice to one role on one step, an excluded term) and asked again,
up to three asks in all. Then each letter is checked on its own.

What is stored: one `raci_cell` unit for every letter the model gave (RC-<step>.<role>.<letter>), a
rejected one as rejected, with the rule it broke in its flags; and the `raci_rows` record with one
row for every step. Nothing about flags (No A, Joint A, No Role) or counts is stored: they are
derived on read, from the letters that are not rejected (DIS-22).

A letter whose role is not in the roles list cannot be put in a cell of the matrix; it is listed in
the run's result and not stored.
"""

from collections.abc import Sequence

from pydantic import JsonValue

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import RunContext
from ai.runs.context import ParsedReply
from ai.verifiers import id_resolves
from ai.verifiers.discover_roles import (
    CellClaim,
    a_trigger_allowed,
    c_and_i_are_inferred,
    every_step_has_a_row,
    inferred_has_verb,
    role_in_list,
    verb_is_substring_of_cited_unit,
)
from ai.verifiers.findings import Finding
from ai.verifiers.ran import VerifierRun
from discover.asks import (
    AskFailed,
    FailedAsk,
    ReplyProblem,
    ask,
    excluded_terms_problem,
    parsed,
    run_failure,
)
from discover.assemble import (
    flags_of,
    is_pending_image_unit,
    live_unit,
    rejected,
    rule_confidence_of,
    step_verification,
)
from discover.extract_work import (
    KIND_CELL,
    MAX_TOKENS_RACI,
    PROMPT_RACI,
    ROWS_RECORD,
    ExtractWork,
    created_by,
)
from discover.prompt_inputs import check_size, extra_text, sources_table, units_json
from discover.roles_replies import RaciReply
from discover.work import MAX_TOKENS_CEILING, Environment
from repository.models import Unit


def _step_payload(steps: Sequence[Unit]) -> str:
    rows: list[JsonValue] = []
    for step in steps:
        extra = step.model_extra or {}
        unit_ids = extra.get("unit_ids")
        rows.append(
            {
                "id": step.id,
                "label": step.label,
                "lane": extra_text(step, "lane"),
                "stage": extra_text(step, "stage"),
                "variant": extra_text(step, "variant"),
                "unit_ids": [u for u in unit_ids if isinstance(u, str)]
                if isinstance(unit_ids, list)
                else [],
                "is_control": bool(extra.get("is_control")),
            }
        )
    return json_input(rows)


def _roles_payload(work: ExtractWork) -> str:
    by_id = {role.id: role.label for role in work.roles}
    return json_input(
        {
            "roles": [{"name": role.label} for role in work.roles],
            "signature_lines": [
                {
                    "unit_id": str((line.model_extra or {}).get("unit_id", "")),
                    "role_name": by_id.get(str((line.model_extra or {}).get("role_id", "")), ""),
                }
                for line in work.signatures
            ],
        }
    )


def _reply_checks(
    reply: ParsedReply, rendered: RenderedPrompt, step_ids: Sequence[str]
) -> RaciReply:
    page = parsed(RaciReply, reply)
    rows = every_step_has_a_row(step_ids, [row.step_id for row in page.rows])
    if rows:
        raise ReplyProblem("every_step_has_a_row", rows[0].reason)
    for row in page.rows:
        seen: set[tuple[str, str]] = set()
        for cell in row.cells:
            key = (cell.role, cell.letter)
            if key in seen:
                raise ReplyProblem(
                    "temp_ids_unique", "a step has the same letter for the same role twice"
                )
            seen.add(key)
    texts = {f"note {n}": note for n, note in enumerate(page.notes, start=1)}
    for n, row in enumerate(page.rows, start=1):
        for name, value in (("row note", row.row_note), ("question hint", row.question_hint)):
            if value:
                texts[f"row {n} {name}"] = value
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    return page


def _cell_ref(step_id: str, role: str, letter: str) -> str:
    return f"{step_id}.{role}.{letter}"


def assign_raci(ctx: RunContext, env: Environment, work: ExtractWork) -> None:
    """Stores the rows of the matrix and every letter the model gave."""
    units = work.units
    by_id: dict[str, Unit] = {unit.id: unit for unit in units}
    steps = work.steps
    step_ids = [step.id for step in steps]
    payload = units_json(units, with_variant=False)
    table = sources_table(env.sources, as_is_only=True)
    steps_json = _step_payload(steps)
    roles_json = _roles_payload(work)
    check_size("the RACI letters", payload, table, steps_json, roles_json)
    rendered = ctx.render(
        PROMPT_RACI,
        {
            "sources_table": table,
            "units_json": payload,
            "steps_json": steps_json,
            "roles_json": roles_json,
        },
    )
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_RACI,
            max_tokens_ceiling=MAX_TOKENS_CEILING,
            unit="raci",
            items_key="rows",
            check=lambda reply: _reply_checks(reply, rendered, step_ids),
            failed=failed,
        )
    except AskFailed as error:
        work.record_failures(failed)
        raise run_failure(PROMPT_RACI, error) from None
    work.record_failures(failed)

    # A cell is named to the verifiers by a short reference the code makes (c-1, c-2 ...). A
    # reference built from the model's role name could be cut when a finding is written, and a
    # finding naming no proposed cell fails the whole reply (ctx.account).
    claims: list[CellClaim] = []
    shorts: dict[str, str] = {}
    for row in page.rows:
        for cell in row.cells:
            short = f"c-{len(claims) + 1}"
            shorts[_cell_ref(row.step_id, cell.role, cell.letter)] = short
            claims.append(
                CellClaim(
                    ref=short,
                    role=cell.role,
                    letter=cell.letter,
                    tag=cell.tag,
                    trigger_kind=cell.trigger_kind,
                    trigger_unit_id=cell.trigger_unit_id,
                    verb=cell.verb,
                    confidence=cell.confidence,
                )
            )
    role_names = [role.label for role in work.roles]
    quotes = {unit.id: unit.excerpt for unit in units}
    run = VerifierRun()
    run.run(id_resolves, [(c.ref, c.trigger_unit_id) for c in claims], set(by_id), what="unit")
    run.run(every_step_has_a_row, step_ids, [row.step_id for row in page.rows])
    run.run(role_in_list, claims, role_names)
    run.run(a_trigger_allowed, claims)
    run.run(c_and_i_are_inferred, claims)
    run.run(inferred_has_verb, claims)
    run.run(verb_is_substring_of_cited_unit, claims, quotes)
    verified = set(ctx.account(rendered, [c.ref for c in claims], run.findings, ran=run.names))

    made = created_by(PROMPT_RACI, rendered.version)
    role_ids = {role.label: role.id for role in work.roles}
    step_by_id = {step.id: step for step in steps}
    cells: list[Unit] = []
    not_stored: list[JsonValue] = []
    row_records: list[JsonValue] = []
    for row in page.rows:
        step = step_by_id[row.step_id]
        variant = extra_text(step, "variant")
        row_id = f"RC-{step.id}"
        row_records.append(
            {
                "id": row_id,
                "pt": variant,
                "step": step.id,
                "kind": "step",
                "label": step.label,
                "row_note": row.row_note,
                "question_hint": row.question_hint,
            }
        )
        for cell in row.cells:
            ref = _cell_ref(row.step_id, cell.role, cell.letter)
            found: list[Finding] = [f for f in run.findings if f.unit_ref == shorts[ref]]
            role_id = role_ids.get(cell.role)
            trigger = by_id.get(cell.trigger_unit_id)
            if role_id is None or trigger is None:
                not_stored.append(
                    {"ref": ref, "reasons": [f.reason for f in found if rejected([f])]}
                )
                continue
            confidence = (
                rule_confidence_of([trigger])
                if cell.tag == "Stated" or cell.confidence is None
                else ("Low" if is_pending_image_unit(trigger) else cell.confidence)
            )
            cells.append(
                live_unit(
                    unit_id=f"{row_id}.{role_id}.{cell.letter}",
                    kind=KIND_CELL,
                    label=f"{role_id} {cell.letter} on {row_id}",
                    source_id=trigger.source_id,
                    location=trigger.location,
                    excerpt=trigger.excerpt,
                    basis=cell.tag,
                    confidence=confidence,
                    verification=step_verification(found, [trigger]),
                    flags=flags_of(found),
                    created_by=made,
                    extra={
                        "row_id": row_id,
                        "role_id": role_id,
                        "letter": cell.letter,
                        "variant": variant,
                        "verb": cell.verb,
                        "note": row.row_note,
                        "trigger_kind": cell.trigger_kind,
                        "trigger_unit_id": trigger.id,
                        "confidence_source": "rule" if cell.tag == "Stated" else "model",
                        "temp_id": shorts[ref],
                        "run_id": ctx.run_id,
                    },
                )
            )
    with env.writing():
        env.store.replace_units(env.initiative_id, KIND_CELL, cells)
        env.repository.write_records(env.initiative_id, ROWS_RECORD, row_records)
        env.store.mark_complete(env.initiative_id, "raci")
    work.kept_cells = sum(1 for cell in cells if cell.verification != "rejected")
    work.notes.extend(page.notes)
    if page.flags:
        work.notes.append(
            f"{len(page.flags)} instruction(s) found inside the documents were ignored "
            "while assigning RACI letters."
        )
    work.sections["raci"] = {
        "steps": len(step_ids),
        "rows": len(row_records),
        "proposed": len(claims),
        "verified": len(verified),
        "rejected": len(claims) - len(verified),
        "stored": len(cells),
        "not_stored": not_stored,
    }
    work.keep(ctx)


__all__ = ["assign_raci"]
