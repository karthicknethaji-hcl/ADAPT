"""Stage 4, "Linking steps to the capability map" (M5 plan sections 2 R9 and 6; spec 05
DIS-14, DIS-17; prompt p06.map_units_to_capabilities).

The units of the As-Is sources are placed on the CONFIRMED baseline map: one level 3 capability
each, or none with a reason, and at most one level 4 that is a child of that level 3. One call
carries all the units and the level 3 and 4 nodes of the baseline. The reply is checked as a whole
(schema, a placement for a unit that was not supplied, a proposed sub-capability that cites a
unit that was not supplied, an excluded term) and thrown away and asked again, up to three
asks in all. A unit whose placement fails `one_parent`, `l4_requires_l3`, `units_accounted` or
`id_resolves` has NO placement stored (the unit itself stays; it is simply not placed). Each
stored placement carries the map version it was made against (R9), so staleness can be computed
on read.

A proposed new level 4 capability is counted on the run and is not stored: it has no screen in M5.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import RunContext
from ai.runs.context import ParsedReply
from ai.verifiers import Placement, id_resolves, one_parent
from ai.verifiers.discover_linking import l4_requires_l3, units_accounted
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
from discover.assemble import placement_record, with_placement
from discover.prompt_inputs import check_size, units_json, usable_units
from discover.replies import LinkReply
from discover.stage_read import record_failures
from discover.stores import KIND_EVIDENCE
from discover.work import (
    MAX_TOKENS_CEILING,
    MAX_TOKENS_LINK,
    PROMPT_LINK,
    Baseline,
    Environment,
    Work,
)
from repository.models import Unit


def _nodes_json(baseline: Baseline) -> str:
    return json_input(
        [
            {
                "id": node.id,
                "level": node.level,
                "name": node.name,
                "parent_id": node.parent_id,
                "why": node.why,
            }
            for node in baseline.nodes
            if node.level in (3, 4)
        ]
    )


def _placements(page: LinkReply) -> list[Placement]:
    return [
        Placement(
            unit_id=item.unit_id,
            l3_id=item.l3_id,
            l4_ids=(item.l4_id,) if item.l4_id else (),
            unplaced_reason=item.unplaced_reason,
        )
        for item in page.placements
    ]


def _reply_checks(reply: ParsedReply, rendered: RenderedPrompt, unit_ids: set[str]) -> LinkReply:
    page = parsed(LinkReply, reply)
    invented = [p.unit_id for p in page.placements if p.unit_id not in unit_ids]
    if invented:
        raise ReplyProblem("units_accounted", "a placement is for a unit that was not supplied")
    for proposal in page.proposed_l4:
        if any(uid not in unit_ids for uid in proposal.unit_ids):
            raise ReplyProblem("id_resolves", "a proposed sub-capability cites a unit not supplied")
    texts = {f"note {n}": note for n, note in enumerate(page.notes, start=1)}
    for n, item in enumerate(page.placements, start=1):
        texts[f"placement {n} reason"] = item.l3_reason
        if item.unplaced_reason:
            texts[f"placement {n} unplaced reason"] = item.unplaced_reason
    for n, proposal in enumerate(page.proposed_l4, start=1):
        texts[f"proposal {n} reason"] = proposal.reason
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    return page


def _verify(page: LinkReply, unit_ids: Sequence[str], baseline: Baseline) -> VerifierRun:
    levels = {node.id: node.level for node in baseline.nodes}
    parents = {node.id: node.parent_id for node in baseline.nodes if node.parent_id is not None}
    placements = _placements(page)
    refs = [(p.unit_id, p.l3_id) for p in page.placements if p.l3_id] + [
        (p.unit_id, p.l4_id) for p in page.placements if p.l4_id
    ]
    run = VerifierRun()
    run.run(one_parent, placements, levels, parents)
    run.run(l4_requires_l3, placements)
    run.run(units_accounted, unit_ids, placements)
    run.run(id_resolves, refs, set(levels), what="capability")
    return run


@dataclass(frozen=True)
class LinkAsked:
    """The model's reply about the placements, checked as a whole. Nothing is stored yet."""

    ids: list[str]
    rendered: RenderedPrompt
    page: LinkReply


def ask_link(ctx: RunContext, env: Environment, work: Work, all_units: Sequence[Unit]) -> LinkAsked:
    """Ask for the placements of the units. It reads only the units it is given and the baseline,
    so it can run beside the stages that make the steps (see discover/prefetch.py)."""
    units = usable_units(all_units, env.roles, as_is_only=True)
    ids = [unit.id for unit in units]
    payload = units_json(units, with_variant=False)
    nodes = _nodes_json(env.baseline)
    check_size("the links to the capability map", payload, nodes)
    rendered = ctx.render(PROMPT_LINK, {"capability_nodes_json": nodes, "units_json": payload})
    known = set(ids)
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_LINK,
            max_tokens_ceiling=MAX_TOKENS_CEILING,
            unit="links",
            check=lambda reply: _reply_checks(reply, rendered, known),
            items_key="placements",
            failed=failed,
        )
    except AskFailed as error:
        record_failures(work, failed)
        raise run_failure(PROMPT_LINK, error) from None
    record_failures(work, failed)
    return LinkAsked(ids, rendered, page)


def link_units(
    ctx: RunContext, env: Environment, work: Work, asked: LinkAsked | None = None
) -> None:
    """Fills each verified unit's placement and stores the units again, in one write. `asked` is
    the reply of a call made earlier; without it the call is made here."""
    if asked is None:
        asked = ask_link(ctx, env, work, list(work.units))
    ids, rendered, page = asked.ids, asked.rendered, asked.page
    run = _verify(page, ids, env.baseline)
    verified = set(ctx.account(rendered, ids, run.findings, ran=run.names))
    counts = Counter(item.unit_id for item in page.placements)
    chosen = {
        item.unit_id: item
        for item in page.placements
        if item.unit_id in verified and counts[item.unit_id] == 1
    }
    updated = []
    for unit in work.units:
        item = chosen.get(unit.id)
        if item is None:
            updated.append(unit)
            continue
        updated.append(
            with_placement(
                unit,
                placement_record(
                    l3_id=item.l3_id,
                    l3_confidence=item.l3_confidence,
                    l3_reason=item.l3_reason,
                    l4_ids=[item.l4_id] if item.l4_id else [],
                    l4_confidence=item.l4_confidence,
                    unplaced_reason=item.unplaced_reason,
                    map_version=env.baseline.version,
                ),
            )
        )
    with env.writing():  # the shared lock; refuses if the baseline was frozen meanwhile
        env.store.replace_units(env.initiative_id, KIND_EVIDENCE, updated)
        env.store.mark_complete(env.initiative_id, "linked", map_version=env.baseline.version)
    work.units = updated
    work.kept_placements = len(chosen)
    work.sections["links"] = {
        "map_version": env.baseline.version,
        "proposed": len(ids),
        "placed": sum(1 for item in chosen.values() if item.l3_id is not None),
        "unplaced_with_reason": sum(1 for item in chosen.values() if item.l3_id is None),
        "rejected": len(ids) - len(verified),
        "proposed_sub_capabilities_not_stored": len(page.proposed_l4),
    }
    work.keep(ctx)


__all__ = ["link_units"]
