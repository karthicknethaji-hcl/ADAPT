"""Stage 2c of "Extracting steps and roles": the process steps and the flows between them (M5
plan sections 2 R8, R11 and 3c; spec 05 DIS-10, DIS-41; prompt p03.extract_steps).

One call carries the As-Is evidence units, the stages and the lanes that passed their checks. The
reply is checked as a whole (schema, a temporary id used twice, an excluded term) and thrown away
and asked again, up to three asks in all. Then every step is checked on its own and judged on its
own checks: one that fails is rejected, listed, and stored as rejected. Steps get ST-01, ST-02 ...
from the order returned, by code.

Kinds of work (23 Nov 2026, prompt version 3). When the stages call found kinds of work (permit
types) and the active prompt takes `kind_of_work`, the steps are asked for ONCE PER KIND: the units
of that kind and the units that apply to every kind go in, and a full map for that kind comes back,
so the shared spine is repeated in each kind (as in the validated process maps). The kind is set on
every step by code, never taken from the reply. Step numbers run on across the kinds. With no kinds,
or a prompt that does not take the input, there is one call, as before.

Nothing is dropped silently (prompt version 3): every unit of kind step, and every arrow line, must
be cited by a step or listed as not placed with a coded reason. A reply that leaves some out is
asked again; the last ask is kept and what is still missing is listed for review.

An order edge ("this step follows that one, and this unit says so") that names a step that does not
exist, a unit that was not supplied, or the step itself is rejected AS A FLOW ONLY: the step is
judged on its own checks. Each other edge is a flow `FL-<from>-<to>`; its confidence is High if
`order_source_present` passed it and Medium if it flagged it for review (rule-derived, plan R8).
An edge the source draws back to an earlier step is a return: it is kept, marked, and left out of
the loop check. Handovers and control points are not stored: they are derived on read.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal

from pydantic import JsonValue

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import RunContext
from ai.runs.context import ParsedReply
from ai.runs.models import RunFailed
from ai.verifiers import (
    OrderEdge,
    id_resolves,
    label_is_substring_of_cited_unit,
    order_source_present,
    units_are_as_is_sources_only,
)
from ai.verifiers.discover_steps import (
    StepDraft,
    control_unit_cites_control_word,
    cut_keeps_negation,
    floated_has_no_order,
    lane_in_list,
    low_if_only_unchecked_vision,
    order_has_no_cycle,
    stage_in_list,
    steps_account_for_units,
)
from ai.verifiers.discover_units import UnitStatus, temp_ids_unique
from ai.verifiers.discover_variants import variant_key
from ai.verifiers.findings import REJECT, REVIEW, Finding
from ai.verifiers.ran import VerifierRun
from discover.asks import (
    MAX_ASKS,
    AskFailed,
    FailedAsk,
    ReplyProblem,
    ask,
    excluded_terms_problem,
    parsed,
    run_failure,
)
from discover.assemble import build_flow_unit, build_step_unit, creator, step_verification
from discover.batching import SPLIT_KINDS, BatchEngine, Task
from discover.ids import flow_id, step_id
from discover.prompt_inputs import (
    check_size,
    extra_text,
    sources_table,
    statement_kind,
    units_json,
    with_declared,
    with_exercise,
)
from discover.replies import StepItem, StepsReply
from discover.serialise import ARROW
from discover.stage_read import record_failures
from discover.stage_stages import as_is_units
from discover.stores import LaneRecord, StageRecord
from discover.work import MAX_TOKENS_CEILING, MAX_TOKENS_STEPS, PROMPT_STEPS, Environment, Work
from repository.models import Unit

#: The name of the optional input that says which kind of work this call is for.
KIND_OF_WORK_INPUT = "kind_of_work"
ACCOUNT_RULE = "steps_account_for_units"


@dataclass(frozen=True)
class _Edge:
    """A valid order edge: `step` follows `follows`, and `order_unit_id` says so."""

    follows: str
    step: str
    order_unit_id: str
    basis: Literal["Stated", "Inferred"] = "Stated"
    label: str | None = None
    is_return: bool = False

    @property
    def ref(self) -> str:
        return flow_id(self.follows, self.step)


@dataclass
class _Batch:
    """What one call (one kind of work, or the whole set) made."""

    steps: list[Unit] = field(default_factory=list)
    flows: list[Unit] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    flows_dropped: list[str] = field(default_factory=list)
    unplaced: dict[str, str] = field(default_factory=dict)


def _tidy(text: str) -> str:
    return " ".join(text.split())


def _required_units(units: Sequence[Unit]) -> set[str]:
    """The units no step may leave out silently: a unit of kind step, and an arrow line."""
    return {u.id for u in units if statement_kind(u) == "step" or ARROW in u.excerpt}


def _cited_by(page: StepsReply) -> set[str]:
    cited = {uid for step in page.steps for uid in step.unit_ids}
    cited.update(entry.order_unit_id for step in page.steps for entry in step.order_from)
    return cited


def _reply_checks(
    reply: ParsedReply, rendered: RenderedPrompt, required: set[str], asks: list[int]
) -> StepsReply:
    page = parsed(StepsReply, reply)
    duplicates = temp_ids_unique([step.temp_id for step in page.steps])
    if duplicates:
        raise ReplyProblem("temp_ids_unique", duplicates[0].reason)
    texts = {f"note {n}": note for n, note in enumerate(page.notes, start=1)}
    for n, step in enumerate(page.steps, start=1):
        if step.dispute_note:
            texts[f"step {n} dispute note"] = step.dispute_note
        if step.question_hint:
            texts[f"step {n} question hint"] = step.question_hint
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    if ACCOUNT_RULE in rendered.verifiers:
        asks.append(1)
        listed = {item.unit_id for item in page.unplaced}
        left = required - _cited_by(page) - listed
        if left and len(asks) < MAX_ASKS:
            # Asked again with the same prompt, never repaired; the last ask is kept and what is
            # still missing is listed for review (`steps_account_for_units`).
            raise ReplyProblem(
                ACCOUNT_RULE,
                f"{len(left)} step or arrow unit(s) are neither cited by a step nor listed as "
                "not placed",
            )
    return page


def _edges(
    ids: Sequence[str], steps: Sequence[StepItem], known_units: set[str]
) -> tuple[list[_Edge], list[Finding]]:
    """The valid edges, and a finding for each edge that is rejected as a flow only."""
    temp_to_real = {step.temp_id: sid for sid, step in zip(ids, steps, strict=True)}
    valid: list[_Edge] = []
    refused: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    for sid, step in zip(ids, steps, strict=True):
        for entry in step.order_from:
            follows = temp_to_real.get(entry.step_temp_id)
            if follows is None:
                ref = f"{sid}<-{entry.step_temp_id}"
                refused.append(
                    Finding("id_resolves", "the order names a step that does not exist", ref)
                )
            elif follows == sid:
                refused.append(
                    Finding(
                        "order_source_present", "a step cannot follow itself", flow_id(sid, sid)
                    )
                )
            elif entry.order_unit_id not in known_units:
                refused.append(
                    Finding(
                        "id_resolves",
                        "the order cites a unit that was not supplied",
                        flow_id(follows, sid),
                    )
                )
            elif entry.order_basis == "Inferred" and entry.order_unit_id not in step.unit_ids:
                # An order read from reading order cites the later step's own unit; any other unit
                # would make it look as if the source said it (prompt p03.extract_steps v2).
                refused.append(
                    Finding(
                        "order_source_present",
                        "an inferred order must cite a unit of the step that follows",
                        flow_id(follows, sid),
                    )
                )
            elif (follows, sid) not in seen:
                seen.add((follows, sid))
                label = _tidy(entry.label) if entry.label and entry.label.strip() else None
                valid.append(
                    _Edge(
                        follows, sid, entry.order_unit_id, entry.order_basis, label, entry.is_return
                    )
                )
    return valid, refused


def _verify(
    ids: Sequence[str],
    steps: Sequence[StepItem],
    edges: Sequence[_Edge],
    units: Sequence[Unit],
    roles: Mapping[str, str],
    lanes: Sequence[LaneRecord],
    stages: Sequence[StageRecord],
    *,
    page: StepsReply,
    required: set[str],
    rendered: RenderedPrompt,
) -> tuple[VerifierRun, set[str]]:
    """Every check the prompt names and the plan adds; also the flows flagged for review."""
    texts = {unit.id: unit.excerpt for unit in units}
    known = set(texts)
    status = {
        unit.id: UnitStatus(unit.id, extra_text(unit, "mode") or "text", unit.verification)
        for unit in units
    }
    pairs = list(zip(ids, steps, strict=True))
    drafts = [
        StepDraft(
            temp_id=sid,
            label=step.label,
            unit_ids=tuple(step.unit_ids),
            position=step.position,
            order_from=tuple(entry.step_temp_id for entry in step.order_from),
            dispute_note=step.dispute_note,
            is_control=step.is_control,
            control_unit_id=step.control_unit_id,
            confidence=step.confidence,
        )
        for sid, step in pairs
    ]
    cited = [(sid, uid) for sid, step in pairs for uid in step.unit_ids]
    run = VerifierRun()
    run.run(id_resolves, cited, known, what="unit")
    run.run(units_are_as_is_sources_only, cited, {u.id: u.source_id for u in units}, roles)
    for sid, step in pairs:
        quotes = [texts[uid] for uid in step.unit_ids if uid in texts]
        run.run(label_is_substring_of_cited_unit, step.label, quotes, unit_ref=sid)
        run.run(cut_keeps_negation, step.label, quotes, unit_ref=sid)
    run.run(lane_in_list, [(sid, s.lane) for sid, s in pairs], [lane.name for lane in lanes])
    run.run(stage_in_list, [(sid, s.stage) for sid, s in pairs], [s.name for s in stages])
    run.run(floated_has_no_order, drafts)
    flagged: set[str] = set()
    run.run(order_source_present, [], texts, list(ids))  # records that it ran when no edge is valid
    for edge in edges:
        if edge.basis == "Inferred":
            continue  # no unit states it, so the check for a sequence word has nothing to look for
        found = run.run(
            order_source_present,
            [OrderEdge(edge.step, edge.follows, edge.order_unit_id)],
            texts,
            list(ids),
        )
        if any(f.action == REVIEW for f in found):
            flagged.add(edge.ref)
    run.run(
        order_has_no_cycle,
        [OrderEdge(e.step, e.follows, e.order_unit_id) for e in edges],
        {(e.step, e.follows) for e in edges if e.is_return},
    )
    run.run(control_unit_cites_control_word, drafts, texts)
    run.run(low_if_only_unchecked_vision, drafts, status)
    if ACCOUNT_RULE in rendered.verifiers:
        run.run(
            steps_account_for_units,
            required,
            _cited_by(page),
            [(item.unit_id, item.reason) for item in page.unplaced],
            known,
        )
    return run, flagged


def _by_name[R: (StageRecord, LaneRecord)](records: Sequence[R], name: str | None) -> R | None:
    if name is None:
        return None
    return next((record for record in records if _tidy(record.name) == _tidy(name)), None)


def _lane_names_for_aliases(
    lanes: Sequence[LaneRecord], items: Sequence[StepItem]
) -> list[StepItem]:
    """A step that names a lane by one of its aliases is given the lane's own name, by code, before
    `lane_in_list` looks at it (the lanes list shows the model both)."""
    by_alias = {variant_key(alias): lane.name for lane in lanes for alias in lane.aliases}
    names = {_tidy(lane.name) for lane in lanes}
    fixed: list[StepItem] = []
    for item in items:
        own = by_alias.get(variant_key(item.lane))
        if own is not None and _tidy(item.lane) not in names:
            item = item.model_copy(update={"lane": own})
        fixed.append(item)
    return fixed


def _kinds_of_work(ctx: RunContext, work: Work) -> list[str | None]:
    """The kinds of work the steps are asked for one by one, or [None] for one call over all."""
    if work.variants and ctx.declares_input(PROMPT_STEPS, KIND_OF_WORK_INPUT):
        return list(work.variants)
    return [None]


def _shown_variants(units: Sequence[Unit], work: Work) -> dict[str, str | None]:
    """The kind of work each unit is shown with: its canonical name, or None when the unit's own
    variant text is not one of the kinds (a section or a form), so it applies to every kind."""
    names = {
        variant_key(w): name for name, aliases in work.variants.items() for w in (name, *aliases)
    }
    shown: dict[str, str | None] = {}
    for unit in units:
        raw = extra_text(unit, "variant")
        shown[unit.id] = names.get(variant_key(raw)) if raw else None
    return shown


@dataclass(frozen=True)
class _Asked:
    """What a worker brings back for one kind of work: the prompt and the reply that passed its
    own checks. Nothing is numbered, verified or stored yet."""

    kind: str | None
    units: Sequence[Unit]
    rendered: RenderedPrompt
    page: StepsReply
    required: set[str]
    stages: Sequence[StageRecord]
    lanes: Sequence[LaneRecord]


def _ask_kind(
    ctx: RunContext,
    env: Environment,
    work: Work,
    units: Sequence[Unit],
    kind: str | None,
    shown: Mapping[str, str | None] | None,
) -> _Asked:
    """Worker part of one call: build the prompt, ask the model, check the reply as a whole. It
    only reads `work`, so the calls of the kinds of work can be asked at the same time."""
    stages = [s for s in work.stage_records if s.verification == "verified"]
    lanes = [lane for lane in work.lane_records if lane.verification == "verified"]
    payload = units_json(units, with_variant=True, with_reading=True, shown_variants=shown)
    table = sources_table(env.sources, as_is_only=True)
    stages_json = json_input(
        [
            {"name": s.name, "name_origin": s.name_origin, "basis": s.basis, "why": s.why}
            for s in stages
        ]
    )
    lanes_json = json_input(
        [
            {"name": lane.name, "aliases": [*lane.aliases]} if lane.aliases else {"name": lane.name}
            for lane in lanes
        ]
    )
    check_size("the steps", payload, table, stages_json, lanes_json)
    inputs = with_exercise(
        ctx,
        PROMPT_STEPS,
        with_declared(
            ctx,
            PROMPT_STEPS,
            {
                "sources_table": table,
                "units_json": payload,
                "stages_json": stages_json,
                "lanes_json": lanes_json,
            },
            kind_of_work=json_input({"name": kind}),
        ),
        env.exercise,
    )
    rendered = ctx.render(PROMPT_STEPS, inputs)
    required = _required_units(units) if ACCOUNT_RULE in rendered.verifiers else set()
    asks: list[int] = []
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_STEPS,
            max_tokens_ceiling=MAX_TOKENS_CEILING,
            unit="steps" if kind is None else f"steps ({kind})",
            check=lambda reply: _reply_checks(reply, rendered, required, asks),
            items_key="steps",
            failed=failed,
        )
    except AskFailed as error:
        record_failures(work, failed)
        raise run_failure(PROMPT_STEPS, error) from None
    record_failures(work, failed)
    return _Asked(kind, units, rendered, page, required, stages, lanes)


def _build_batch(ctx: RunContext, env: Environment, asked: _Asked, first_number: int) -> _Batch:
    """Coordinator part of one call: the step ids (they run on from the kinds before), the checks of
    every step and flow, the counts, the units. Called in the order of the kinds of work."""
    kind, units, rendered, required = asked.kind, asked.units, asked.rendered, asked.required
    stages, lanes, page = asked.stages, asked.lanes, asked.page
    items = _lane_names_for_aliases(lanes, page.steps)
    page = page.model_copy(update={"steps": items})
    ids = [step_id(first_number + n) for n in range(len(page.steps))]
    by_id = {unit.id: unit for unit in units}
    edges, refused = _edges(ids, page.steps, set(by_id))
    run, flagged = _verify(
        ids,
        page.steps,
        edges,
        units,
        env.roles,
        lanes,
        stages,
        page=page,
        required=required,
        rendered=rendered,
    )
    findings = [*run.findings, *refused]
    proposed = [*ids, *(edge.ref for edge in edges), *(f.unit_ref or "" for f in refused)]
    verified = set(ctx.account(rendered, proposed, findings, ran=run.names))
    made = creator(PROMPT_STEPS, rendered.version)
    # The kind of work is set by code on every step of a call made for one kind.
    variants = {
        sid: (kind if kind is not None else step.variant)
        for sid, step in zip(ids, page.steps, strict=True)
    }
    steps: list[Unit] = []
    for sid, item in zip(ids, page.steps, strict=True):
        cited_units = [by_id[uid] for uid in item.unit_ids if uid in by_id]
        mine = [f for f in findings if f.unit_ref == sid]
        if not cited_units and not any(f.action == REJECT for f in mine):
            mine.append(Finding("id_resolves", "the step cites no evidence unit that exists", sid))
        lane = _by_name(lanes, item.lane)
        stage = _by_name(stages, item.stage)
        steps.append(
            build_step_unit(
                step_id=sid,
                temp_id=item.temp_id,
                label=item.label,
                first_unit=cited_units[0] if cited_units else None,
                unit_ids=[uid for uid in item.unit_ids if uid in by_id],
                basis=item.basis,
                confidence=item.confidence,
                lane_name=item.lane if lane is None else lane.name,
                lane_id=None if lane is None else lane.id,
                stage_name=item.stage if stage is None else stage.name,
                stage_id=None if stage is None else stage.id,
                variant=variants[sid],
                position=item.position,
                dispute_note=item.dispute_note,
                is_control=item.is_control,
                control_unit_id=item.control_unit_id,
                question_hint=item.question_hint,
                verification=step_verification(mine, cited_units),
                findings=mine,
                run_id=ctx.run_id,
                created_by=made,
                is_decision=item.is_decision,
            )
        )
    stored_steps = {step.id for step in steps}
    dropped = [edge.ref for edge in edges if {edge.follows, edge.step} - stored_steps]
    flows = [
        build_flow_unit(
            from_step=edge.follows,
            to_step=edge.step,
            flow_unit_id=edge.ref,
            order_unit=by_id[edge.order_unit_id],
            confidence="Medium" if edge.basis == "Inferred" or edge.ref in flagged else "High",
            basis=edge.basis,
            variant=variants.get(edge.follows),
            run_id=ctx.run_id,
            created_by=made,
            label=edge.label,
            is_return=edge.is_return,
        )
        for edge in edges
        if edge.ref not in dropped
    ]
    return _Batch(
        steps=steps,
        flows=flows,
        counts={
            "proposed": len(proposed),
            "verified": len(verified),
            "rejected": len(set(proposed)) - len(verified),
            "flows_rejected": len(refused),
        },
        flows_dropped=list(dropped),
        unplaced={item.unit_id: item.reason for item in page.unplaced},
    )


def _ask_all(
    ctx: RunContext,
    env: Environment,
    work: Work,
    kinds: Sequence[str | None],
    chosen_for: Sequence[Sequence[Unit]],
    shown: Mapping[str, str | None] | None,
) -> list[_Asked]:
    """Ask for every kind of work, `env.concurrency` at a time (23 Nov 2026). The calls do not
    depend on each other: each is given its own units and the same stages and lanes. A reply that
    keeps failing its checks ends the run with the same error as before, naming the first kind (in
    the order of the kinds) that failed; pushback from the API is waited out by the engine."""
    results: dict[int, _Asked | RunFailed] = {}

    def task(index: int, kind: str | None) -> Task:
        label = "steps" if kind is None else f"steps ({kind})"

        def run() -> object:
            try:
                return _ask_kind(ctx, env, work, chosen_for[index], kind, shown)
            except RunFailed as error:
                if error.kind in SPLIT_KINDS:
                    return (
                        error  # the call's own failure: kept, and raised in the order of the kinds
                    )
                raise

        def commit(result: object) -> None:
            assert isinstance(result, (_Asked, RunFailed))
            results[index] = result

        def give_up(reason: str) -> None:
            why = reason.rsplit(": ", 1)[-1]
            raise RunFailed(
                "steps_failed",
                f"The call for {label} could not be made after retries ({why}). "
                "Nothing from this stage was kept. Retry asks again.",
                retryable=True,
            )

        return Task(label, 1, run, commit, lambda: None, give_up)

    BatchEngine(ctx, concurrency=env.concurrency).run(
        [task(index, kind) for index, kind in enumerate(kinds)]
    )
    ordered = [results[index] for index in range(len(kinds))]
    for result in ordered:
        if isinstance(result, RunFailed):
            raise result
    return [result for result in ordered if isinstance(result, _Asked)]


def extract_steps(ctx: RunContext, env: Environment, work: Work) -> None:
    """Fills `work.steps` and `work.flows`. Nothing is stored yet: stage 3 stores them."""
    units = as_is_units(env, work)
    kinds = _kinds_of_work(ctx, work)
    shown = None if kinds == [None] else _shown_variants(units, work)
    chosen_for = [
        units
        if kind is None or shown is None
        else [u for u in units if shown.get(u.id) in (None, kind)]
        for kind in kinds
    ]
    asked = _ask_all(ctx, env, work, kinds, chosen_for, shown)
    batches: list[_Batch] = []
    steps: list[Unit] = []
    for result in asked:  # the order of the kinds, so the ids do not depend on who finished first
        ctx.checkpoint()
        batch = _build_batch(ctx, env, result, len(steps) + 1)
        batches.append(batch)
        steps.extend(batch.steps)
    flows = [flow for batch in batches for flow in batch.flows]
    work.steps, work.flows = steps, flows
    section: dict[str, JsonValue] = {
        "proposed": sum(b.counts["proposed"] for b in batches),
        "verified": sum(b.counts["verified"] for b in batches),
        "rejected": sum(b.counts["rejected"] for b in batches),
        "stored_steps": len(steps),
        "stored_flows": len(flows),
        "flows_rejected": sum(b.counts["flows_rejected"] for b in batches),
        # A flow whose end is not a stored step is not stored; it is listed here (finding 7).
        "flows_dropped": [ref for b in batches for ref in b.flows_dropped],
    }
    if kinds != [None]:
        section["kinds_of_work"] = [k for k in kinds if k is not None]
        section["steps_by_kind"] = {
            str(kind): len(batch.steps) for kind, batch in zip(kinds, batches, strict=True)
        }
    unplaced = {uid: why for b in batches for uid, why in b.unplaced.items()}
    if unplaced:
        section["unplaced_units"] = dict(sorted(unplaced.items()))
    work.sections["steps"] = section


__all__ = ["KIND_OF_WORK_INPUT", "extract_steps"]
