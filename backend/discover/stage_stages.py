"""Stage 2b of "Extracting steps and roles": the stages and lanes (M5 plan sections 3c and 6;
spec 05 DIS-40; prompt p03.propose_stages_and_lanes).

One call carries ALL the evidence units of the As-Is sources, not chunked: a set too large fails
the run with a named reason. Stages are used as the sources name them or labelled by the model;
lanes are the roles as the sources write them. The reply is checked as a whole (schema, temporary
ids used twice, an excluded term, a dispute that cites a unit that does not exist) and thrown away
and asked again, up to three asks in all. Then each stage and lane is checked on its own: one that
fails is rejected, listed, and never used by the steps.

Stages and lanes get their real ids (STG-01, LN-01) from their order in the reply, by code.
"""

from collections.abc import Mapping, Sequence

from ai.prompt_loader import RenderedPrompt
from ai.runs import RunContext
from ai.runs.context import ParsedReply
from ai.runs.models import RunFailed
from ai.verifiers import id_resolves, units_are_as_is_sources_only
from ai.verifiers.discover_stages import (
    LaneDraft,
    StageDraft,
    lane_name_is_substring_of_a_cited_unit,
    stage_source_wording_is_substring_of_a_cited_unit,
    stated_matches_source_wording,
)
from ai.verifiers.discover_units import temp_ids_unique
from ai.verifiers.findings import REJECT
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
from discover.assemble import build_lane_record, build_stage_record, creator
from discover.ids import lane_id, stage_id
from discover.prompt_inputs import (
    check_size,
    sources_table,
    units_json,
    usable_units,
    with_exercise,
)
from discover.replies import StagesReply
from discover.stage_read import record_failures
from discover.stores import LaneRecord, StageRecord
from discover.work import MAX_TOKENS_CEILING, MAX_TOKENS_STAGES, PROMPT_STAGES, Environment, Work
from repository.models import Unit


def as_is_units(env: Environment, work: Work) -> list[Unit]:
    return usable_units(work.units, env.roles, as_is_only=True)


def _lane_problem(page: StagesReply, unit_texts: Mapping[str, str]) -> ReplyProblem | None:
    """A lane whose name is not in the quote of any unit it cites. The reply is asked again with
    the same prompt and is never repaired; the last ask is kept as it is and the lane is rejected on
    its own (`_verify`), so a stubborn lane never fails the run."""
    lanes = [
        LaneDraft(f"l-{n}", lane.name, tuple(lane.unit_ids))
        for n, lane in enumerate(page.lanes, start=1)
    ]
    rejected = {
        f.unit_ref
        for f in lane_name_is_substring_of_a_cited_unit(lanes, unit_texts)
        if f.action == REJECT
    }
    if not rejected:
        return None
    names = ", ".join(lane.name for lane in lanes if lane.temp_id in rejected)
    return ReplyProblem(
        "lane_name_is_substring_of_a_cited_unit",
        f"{len(rejected)} lane(s) are not named in the units they cite ({names[:120]})",
    )


def _reply_checks(
    reply: ParsedReply, rendered: RenderedPrompt, unit_texts: Mapping[str, str], asks: list[int]
) -> StagesReply:
    page = parsed(StagesReply, reply)
    duplicates = temp_ids_unique([item.temp_id for item in page.stages]) or temp_ids_unique(
        [item.temp_id for item in page.lanes]
    )
    if duplicates:
        raise ReplyProblem("temp_ids_unique", duplicates[0].reason)
    unknown = [
        unit_id
        for dispute in page.disputes
        for unit_id in dispute.unit_ids
        if unit_id not in unit_texts
    ]
    if unknown:
        raise ReplyProblem("id_resolves", "a dispute cites a unit that was not supplied")
    texts = {f"note {n}": note for n, note in enumerate(page.notes, start=1)}
    for n, stage in enumerate(page.stages, start=1):
        texts[f"stage {n} why"] = stage.why
    for n, dispute in enumerate(page.disputes, start=1):
        texts[f"dispute {n} topic"] = dispute.topic
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    asks.append(1)
    lane_problem = _lane_problem(page, unit_texts)
    if lane_problem is not None and len(asks) < MAX_ASKS:
        raise lane_problem
    return page


def _verify(
    page: StagesReply,
    stage_ids: Sequence[str],
    lane_ids: Sequence[str],
    units: Sequence[Unit],
    roles: Mapping[str, str],
) -> VerifierRun:
    texts = {unit.id: unit.excerpt for unit in units}
    known = set(texts)
    owners_s = list(zip(stage_ids, page.stages, strict=True))
    owners_l = list(zip(lane_ids, page.lanes, strict=True))
    stages = [
        StageDraft(sid, s.name, s.name_origin, s.basis, tuple(s.unit_ids)) for sid, s in owners_s
    ]
    lanes = [LaneDraft(lid, lane.name, tuple(lane.unit_ids)) for lid, lane in owners_l]
    cited = [(sid, uid) for sid, s in owners_s for uid in s.unit_ids] + [
        (lid, uid) for lid, lane in owners_l for uid in lane.unit_ids
    ]
    run = VerifierRun()
    run.run(id_resolves, cited, known, what="unit")
    run.run(
        units_are_as_is_sources_only,
        cited,
        {unit.id: unit.source_id for unit in units},
        roles,
    )
    run.run(stage_source_wording_is_substring_of_a_cited_unit, stages, texts)
    run.run(lane_name_is_substring_of_a_cited_unit, lanes, texts)
    run.run(stated_matches_source_wording, stages)
    return run


def propose_stages_and_lanes(ctx: RunContext, env: Environment, work: Work) -> None:
    """Fills `work.stage_records`, `work.lane_records` and `work.disputes`. Nothing is stored yet:
    stage 3 stores the process map."""
    units = as_is_units(env, work)
    if not units:
        raise RunFailed(
            "no_units",
            "No evidence unit from an As-Is source passed its checks, so there is nothing to "
            "build the process map from. The units that were found are listed on the run.",
        )
    payload = units_json(units, with_variant=True)
    table = sources_table(env.sources, as_is_only=True)
    check_size("the stages and lanes", payload, table)
    rendered = ctx.render(
        PROMPT_STAGES,
        with_exercise(
            ctx, PROMPT_STAGES, {"sources_table": table, "units_json": payload}, env.exercise
        ),
    )
    unit_texts = {unit.id: unit.excerpt for unit in units}
    asks: list[int] = []
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_STAGES,
            max_tokens_ceiling=MAX_TOKENS_CEILING,
            unit="stages-and-lanes",
            check=lambda reply: _reply_checks(reply, rendered, unit_texts, asks),
            items_key="stages",
            failed=failed,
        )
    except AskFailed as error:
        record_failures(work, failed)
        raise run_failure(PROMPT_STAGES, error) from None
    record_failures(work, failed)
    stage_ids = [stage_id(n) for n in range(1, len(page.stages) + 1)]
    lane_ids = [lane_id(n) for n in range(1, len(page.lanes) + 1)]
    run = _verify(page, stage_ids, lane_ids, units, env.roles)
    verified = set(ctx.account(rendered, [*stage_ids, *lane_ids], run.findings, ran=run.names))
    made = creator(PROMPT_STAGES, rendered.version)
    stages: list[StageRecord] = []
    lanes: list[LaneRecord] = []
    for sid, item in zip(stage_ids, page.stages, strict=True):
        found = [f for f in run.findings if f.unit_ref == sid]
        stages.append(
            build_stage_record(
                stage_id=sid,
                temp_id=item.temp_id,
                name=item.name,
                name_origin=item.name_origin,
                basis=item.basis,
                confidence=item.confidence,
                why=item.why,
                unit_ids=item.unit_ids,
                findings=found,
                created_by=made,
                run_id=ctx.run_id,
            )
        )
    for lid, lane in zip(lane_ids, page.lanes, strict=True):
        found = [f for f in run.findings if f.unit_ref == lid]
        lanes.append(
            build_lane_record(
                lane_id=lid,
                temp_id=lane.temp_id,
                name=lane.name,
                unit_ids=lane.unit_ids,
                findings=found,
                created_by=made,
                run_id=ctx.run_id,
            )
        )
    work.stage_records, work.lane_records = stages, lanes
    work.disputes = [(d.topic, list(d.unit_ids)) for d in page.disputes]
    work.sections["stages_and_lanes"] = {
        "proposed": len(stage_ids) + len(lane_ids),
        "verified": len(verified),
        "rejected": len(stage_ids) + len(lane_ids) - len(verified),
    }


__all__ = ["as_is_units", "propose_stages_and_lanes"]
