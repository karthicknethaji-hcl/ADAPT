"""The P-12 pipeline for the Process Map: refine the as-is process by talking it through (spec 05
DIS-38; spec 02 AIS-18, AIS-19, section 4.7; the p12.refine_process prompt; M5 plan sections 2, 4).

The stages are the real steps the product performs and nothing else (FRM-23), named as the Frame
Refine names its own: collecting the scope the model is shown, one model call (asked again when the
reply fails its own checks), checking each proposal. The model PROPOSES; the scripts VERIFY; nothing
changes the map here. A proposal that passes is stored with the assistant's message, pending, with
the state of what it touches; a proposal that fails is counted, listed on the run, NOT offered, and
the message says that it was not and why, in rules and ids and never in the model's words (A5).

A reply that fails its own checks (it does not fit the schema) is thrown away, never repaired, and
the model is asked again, up to three asks in all (M4 decision 46, `asks.py`); three failed asks end
the run and name the rule. A PROPOSAL that fails a verifier is not a failed ask: the rest of the
reply stands, and each proposal is judged on its own.

The checks a proposal passes: op_fields_consistent, targets_within_scope (both ends of a flow),
id_resolves, lane_in_list and stage_in_list (the data's own, never "Not stated in source" for a
reassignment), label_unchanged, evidence_unit_exists_if_present, flow_runs_left_to_right,
refine_add_step_is_cited (V2), and forbidden_terms_absent over the text the model wrote. A dry run
of the Apply (`refine_apply.plan_apply`) finds what the edit rules would refuse: a flow between
steps of different variants, a flow already there, a role the step already has.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The pipeline id is "P-12-process". The Frame Refine's runs are "P-12" and the Frame panel
  reads the latest run of its own id, so a different id keeps the two panels from showing each
  other's runs. One active refine run per initiative follows from the run service's own rule.
- [P] Each proposal is checked alone, against the map as it is now (not as it would be after the
  proposals before it), because each is applied or discarded alone.
- [P] An `add_flow` with no evidence unit is refused the same way an `add_step` is (the plan's
  assumption), under the verifier name `evidence_unit_exists_if_present`.
- [P] What the dry run refuses is shown under the name `map_rules`, and its reason is the edit
  module's own plain sentence without its closing "Nothing was changed."
- [P] A message the excluded-term check flags is NOT shown: the chat says "I could not offer that:
  the reply failed a wording check." and the finding is a review on the run (M5 review finding 8;
  M4 decision 40 showed it, and the Frame Refine still does). A term in a proposal's own reason or
  comment rejects the proposal.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Final

from pydantic import BaseModel, ConfigDict, JsonValue

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import PipelineDef, RunContext, RunFailed, StageDef
from ai.runs.context import ParsedReply
from ai.verifiers import (
    DEFAULT_FORBIDDEN_TERMS,
    Finding,
    forbidden_terms_absent,
    id_resolves,
    targets_within_scope,
)
from ai.verifiers.discover_refine import (
    NewStep,
    RefineOp,
    evidence_unit_exists_if_present,
    flow_runs_left_to_right,
    label_unchanged,
    op_fields_consistent,
    refine_add_step_is_cited,
    refine_targets,
    step_parent_of,
)
from ai.verifiers.discover_steps import lane_in_list, stage_in_list
from ai.verifiers.ran import VerifierRun
from ai.verifiers.structure import shown
from discover import asks, refine_context
from discover.edit_errors import EditRefused
from discover.ingest import DiscoverIngest
from discover.map_context import MapContext
from discover.refine_apply import offer_fingerprint, plan_apply
from discover.refine_context import Facts
from discover.refine_store import (
    ChatMessage,
    ChatRecord,
    RefineChatStore,
    StoredNewStep,
    StoredProposal,
    StoredScope,
)
from discover.stores import KIND_STEP, DiscoverStore
from frame.refine_pipeline import STAGE_ASKING, STAGE_CHECKING, STAGE_COLLECTING
from repository.clock import Clock
from repository.interface import Repository

PROMPT_ID: Final = "p12.refine_process"
PIPELINE_ID: Final = "P-12-process"
MAX_TOKENS: Final = 4000

RECENT_MESSAGES: Final = 6
NO_EARLIER_MESSAGES: Final = "(no earlier messages)"
NOT_OFFERED: Final = "I could not offer that change"
#: Reasons shown for one change that was not offered; the run record holds every one.
REASONS_SHOWN: Final = 2
#: The name a finding of the dry run is shown under (module note).
MAP_RULES: Final = "map_rules"
_ID_SHOWN: Final = 40
_CLOSING_SENTENCES: Final = (" Nothing was changed.", " Nothing was added.")

_STRICT = ConfigDict(extra="forbid", strict=True)


# --- the reply ------------------------------------------------------------------------------------


class _ReplyNewStep(BaseModel):
    model_config = _STRICT

    label: str
    lane: str
    stage: str | None


class _ReplyProposal(BaseModel):
    model_config = _STRICT

    op: str
    step_id: str | None
    to_lane: str | None
    to_stage: str | None
    from_step_id: str | None
    to_step_id: str | None
    evidence_unit_id: str | None
    new_step: _ReplyNewStep | None
    comment: str | None
    reason: str


class _ReplyFlag(BaseModel):
    model_config = _STRICT

    kind: str
    text: str


class RefineReply(BaseModel):
    """The reply as the prompt's schema gives it."""

    model_config = _STRICT

    message: str
    needs_clarification: str | None
    proposals: list[_ReplyProposal]
    flags: list[_ReplyFlag]


def _op_of(item: _ReplyProposal) -> RefineOp:
    new = item.new_step
    return RefineOp(
        op=item.op,
        step_id=item.step_id,
        to_lane=item.to_lane,
        to_stage=item.to_stage,
        from_step_id=item.from_step_id,
        to_step_id=item.to_step_id,
        evidence_unit_id=item.evidence_unit_id,
        new_step=None if new is None else NewStep(new.label, new.lane, new.stage),
        comment=item.comment,
        reason=item.reason,
    )


def op_from_stored(proposal: StoredProposal) -> RefineOp:
    """A stored proposal as the op the verifiers take."""
    new = proposal.new_step
    return RefineOp(
        op=proposal.op,
        step_id=proposal.step_id,
        to_lane=proposal.to_lane,
        to_stage=proposal.to_stage,
        from_step_id=proposal.from_step_id,
        to_step_id=proposal.to_step_id,
        evidence_unit_id=proposal.evidence_unit_id,
        new_step=None if new is None else NewStep(new.label, new.lane, new.stage),
        comment=proposal.comment,
        reason=proposal.reason,
    )


def _check_reply(reply: ParsedReply) -> RefineReply:
    """The reply as typed, or the reply's own failure (it does not fit the schema)."""
    return asks.parsed(RefineReply, reply)


# --- what the model is told -----------------------------------------------------------------------


def _escape_angles(text: str) -> str:
    """The same escape as a JSON input (`json_input`): a closing tag cannot be carried into a data
    block through text that was stored from an earlier turn."""
    return text.replace("<", "\\u003c").replace(">", "\\u003e")


def history_lines(chat: ChatRecord, current_id: str) -> str:
    """The last messages before the current one, one line each: "Consultant: ..." or "Assistant:
    ...". A message is one line however it was written, so it cannot pass for another speaker."""
    earlier = [message for message in chat.messages if message.id != current_id]
    shown_messages = earlier[-RECENT_MESSAGES:]
    if not shown_messages:
        return NO_EARLIER_MESSAGES
    return "\n".join(
        f"{'Consultant' if message.role == 'user' else 'Assistant'}: "
        f"{_escape_angles(' '.join(message.text.split()))}"
        for message in shown_messages
    )


def prompt_inputs(
    ctx: MapContext,
    scope: StoredScope,
    step_ids: Sequence[str],
    facts: Facts,
    chat: ChatRecord,
    current_id: str,
    user_message: str,
) -> dict[str, str]:
    """The prompt's five inputs, built from stored data and never by the model (AIS-18)."""
    return {
        "scope_label": _escape_angles(refine_context.scope_label(ctx, scope, step_ids)),
        "scope_ids": json_input(list(step_ids)),
        "context_json": refine_context.context_json(ctx, step_ids, facts),
        "recent_messages": history_lines(chat, current_id),
        "user_message": user_message,  # a closing tag in it stops the request (prompt loader)
    }


# --- checking one proposal ------------------------------------------------------------------------


def _plain(reason: str) -> str:
    """An edit module's sentence as a reason: its closing "Nothing was changed." is left off."""
    text = reason.strip()
    for closing in _CLOSING_SENTENCES:
        text = text.removesuffix(closing)
    return text


def _safe(op: RefineOp) -> RefineOp:
    """The op with every id cut to the length a reason may show, so a reason never carries more of
    a model-written id than that. An id of that length or less is unchanged."""

    def cut(value: str | None) -> str | None:
        return None if value is None else shown(value, _ID_SHOWN)

    return replace(
        op,
        step_id=cut(op.step_id),
        from_step_id=cut(op.from_step_id),
        to_step_id=cut(op.to_step_id),
        evidence_unit_id=cut(op.evidence_unit_id),
    )


def _lane_names(ctx: MapContext, facts: Facts, op: RefineOp) -> set[str]:
    """The lanes this op may name: those of the step's variant for a move, those of the cited unit's
    variant for an added step (every lane when that is not known)."""
    variant: str | None = None
    cited = facts.units.get(op.evidence_unit_id) if op.evidence_unit_id is not None else None
    if op.op == "add_step" and cited is not None:
        variant = refine_context.variant_of_unit(cited)
    elif op.step_id is not None:
        step = ctx.step(op.step_id)
        variant = step.variant if step is not None else None
    return refine_context.lane_choices(ctx, variant)


def _store_form(proposal_id: str, op: RefineOp, fingerprint: str) -> StoredProposal:
    new = op.new_step
    return StoredProposal.model_validate(
        {
            "id": proposal_id,
            "op": op.op,
            "step_id": op.step_id,
            "to_lane": op.to_lane,
            "to_stage": op.to_stage,
            "from_step_id": op.from_step_id,
            "to_step_id": op.to_step_id,
            "evidence_unit_id": op.evidence_unit_id,
            "new_step": None
            if new is None
            else StoredNewStep(label=new.label, lane=new.lane, stage=new.stage).model_dump(),
            "comment": op.comment,
            "reason": (op.reason or "").strip(),
            "title": "",
            "detail": "",
            "status": "pending",
            "fingerprint": fingerprint,
        }
    )


@dataclass
class _Checked:
    findings: list[Finding] = field(default_factory=list)
    proposal: StoredProposal | None = None


def check_proposal(
    ctx: MapContext,
    facts: Facts,
    op: RefineOp,
    proposal_id: str,
    *,
    forbidden: Sequence[str],
    run: VerifierRun,
    at: str,
    created_by: str,
    run_id: str,
) -> _Checked:
    """Every check over one proposal, alone, against the map as it is now. `findings` is empty and
    `proposal` is set when it passes. A finding's unit is the proposal id."""
    safe = _safe(op)
    canonical = replace(safe, to_stage=refine_context.canonical_stage(ctx, safe.to_stage))
    out = _Checked()

    def add(found: Sequence[Finding], *, prefix: bool = False) -> None:
        for finding in found:
            reason = f"{finding.unit_ref}: {finding.reason}" if prefix else finding.reason
            out.findings.append(Finding(finding.verifier, reason, proposal_id, finding.action))

    step_ids = {step.id for step in ctx.steps}
    ops = [canonical]
    add(run.run(op_fields_consistent, ops))
    add(
        run.run(
            targets_within_scope, refine_targets(ops), facts.scope_ids, step_parent_of(step_ids)
        )
    )
    named = [i for i in (safe.step_id, safe.from_step_id, safe.to_step_id) if i is not None]
    add(run.run(id_resolves, [(proposal_id, i) for i in named], step_ids, what="step"))
    lanes = [(proposal_id, lane) for lane in (op.to_lane,) if lane is not None]
    if op.op == "add_step" and op.new_step is not None:
        lanes.append((proposal_id, op.new_step.lane))
    add(run.run(lane_in_list, lanes, _lane_names(ctx, facts, op), allow_not_stated=False))
    stages = refine_context.stage_choices(ctx)
    moved = [(proposal_id, op.to_stage)] if op.to_stage else []
    add(run.run(stage_in_list, moved, stages, allow_null=False))
    own = [(proposal_id, op.new_step.stage)] if op.new_step and op.new_step.stage else []
    add(run.run(stage_in_list, own, stages, allow_null=True))
    add(run.run(evidence_unit_exists_if_present, ops, facts.unit_source, facts.source_role))
    if op.op == "add_flow" and op.evidence_unit_id is None:
        add(
            [
                Finding(
                    "evidence_unit_exists_if_present",
                    "an added flow must cite an existing As-Is evidence unit and cites none",
                    proposal_id,
                )
            ]
        )
    add(
        run.run(
            flow_runs_left_to_right,
            ops,
            {step.id: refine_context.stage_name(ctx, step.stage_id) for step in ctx.steps},
            [stage.name for stage in ctx.stages],
            {(flow.from_id, flow.to_id) for flow in ctx.flows if not flow.removed},
        )
    )
    add(
        run.run(
            refine_add_step_is_cited, ops, facts.unit_source, facts.source_role, facts.unit_texts
        )
    )
    texts = {"reason": op.reason or ""}
    if op.comment is not None:
        texts["comment"] = op.comment
    add(run.run(forbidden_terms_absent, texts, forbidden), prefix=True)

    candidate = _store_form(
        proposal_id, op, offer_fingerprint(ctx, _store_form(proposal_id, op, ""))
    )
    before = {unit.id: unit.label for unit in ctx.step_units}
    after = before
    if not any(found.action == "reject" for found in out.findings):
        try:
            plan = plan_apply(ctx, candidate, at=at, run_id=run_id, created_by=created_by)
        except EditRefused as error:
            add([Finding(MAP_RULES, _plain(str(error)), proposal_id)])
        else:
            if plan.kind == KIND_STEP:
                after = {unit.id: unit.label for unit in plan.after}
    add(run.run(label_unchanged, before, after))
    if not any(found.action == "reject" for found in out.findings):
        out.proposal = candidate
    return out


# --- describing -----------------------------------------------------------------------------------


def _clean(text: str) -> str:
    return " ".join(text.split())


def _step_ref(ctx: MapContext, step_id: str | None) -> str:
    step = None if step_id is None else ctx.step(step_id)
    if step is None:
        return step_id or "a step"
    return f"{step.id} “{_clean(step.label)}”"


def describe_proposal(ctx: MapContext, proposal: StoredProposal) -> tuple[str, str]:
    """The card's title and detail. The title says what Apply will do, in names the map holds; the
    detail is the reason (the comment for a comment). Names are text only."""
    reason = _clean(proposal.reason)
    match proposal.op:
        case "reassign_lane":
            lane = _clean(proposal.to_lane or "")
            return f"Move {_step_ref(ctx, proposal.step_id)} to the role “{lane}”", reason
        case "reassign_stage":
            stage = _clean(proposal.to_stage or "")
            return f"Move {_step_ref(ctx, proposal.step_id)} to the stage “{stage}”", reason
        case "add_flow":
            ends = (
                f"{_step_ref(ctx, proposal.from_step_id)} to {_step_ref(ctx, proposal.to_step_id)}"
            )
            return f"Connect {ends}", reason
        case "remove_flow":
            ends = (
                f"{_step_ref(ctx, proposal.from_step_id)} to {_step_ref(ctx, proposal.to_step_id)}"
            )
            return f"Remove the flow from {ends}", reason
        case "add_step":
            new = proposal.new_step
            label = _clean(new.label) if new is not None else ""
            lane = f" in the role “{_clean(new.lane)}”" if new is not None else ""
            return f"Add the step “{label}”{lane}", reason
        case "reject_step":
            return f"Reject {_step_ref(ctx, proposal.step_id)}", reason
        case "add_comment":
            return f"Comment on {_step_ref(ctx, proposal.step_id)}", _clean(proposal.comment or "")
    return "Change the process map", reason  # pragma: no cover


def _reasons(findings: Sequence[Finding], proposal_id: str) -> str:
    """Why one change was not offered: each finding's reason, the first few, then a count of the
    rest. The name of the check is not shown (M5 end-to-end check, O1); the run record keeps it."""
    seen: dict[str, None] = {}
    for finding in findings:
        if finding.unit_ref == proposal_id and finding.action == "reject":
            seen[finding.reason] = None
    reasons = list(seen)
    first = reasons[:REASONS_SHOWN]
    more = len(reasons) - len(first)
    return "; ".join(first) + (f"; and {more} more" if more > 0 else "")


def not_offered_line(reasons: str) -> str:
    return f"{NOT_OFFERED}: {reasons}."


#: What the chat shows in place of a model message that failed the wording check (M5 review,
#: finding 8). The finding stays on the run record; the model's words are not shown.
WORDING_FAILED: Final = "I could not offer that: the reply failed a wording check."


def reply_text_findings(
    texts: Mapping[str, str], forbidden: Sequence[str], run: VerifierRun
) -> list[Finding]:
    """The excluded-term check over the reply's own words (its message and its question). A finding
    here is a REVIEW on the run record. The words themselves are not shown: the chat says
    `WORDING_FAILED` in their place (finding 8 of the M5 review; before it the message reached the
    chat unmarked, which M4 decision 40 had taken as a design choice)."""
    return [
        Finding(f.verifier, f"{f.unit_ref}: {f.reason}", f.unit_ref, "review")
        for f in run.run(forbidden_terms_absent, texts, forbidden)
    ]


# --- the pipeline ---------------------------------------------------------------------------------

_VERIFIERS_OVER_NOTHING: Final = (
    op_fields_consistent,
    targets_within_scope,
    id_resolves,
    lane_in_list,
    stage_in_list,
    label_unchanged,
    evidence_unit_exists_if_present,
    flow_runs_left_to_right,
    refine_add_step_is_cited,
)


@dataclass
class _Work:
    """What one stage hands the next. A run is driven by one thread, so this is not shared."""

    rendered: RenderedPrompt | None = None
    reply: RefineReply | None = None
    parsed: ParsedReply | None = None
    failed_asks: list[asks.FailedAsk] = field(default_factory=list)
    step_ids: list[str] = field(default_factory=list)


def build_refine_pipeline(
    *,
    repository: Repository,
    store: DiscoverStore,
    ingest: DiscoverIngest,
    chats: RefineChatStore,
    initiative_id: str,
    user_message: str,
    user_message_id: str,
    scope: StoredScope,
    step_ids: Sequence[str],
    non_synthetic_sources: int,
    switch_on: bool,
    clock: Clock,
) -> PipelineDef:
    work = _Work(step_ids=list(step_ids))

    def current_map() -> MapContext:
        """The map as it is now (it may have changed while the model worked)."""
        try:
            return refine_context.read_map(repository, store, initiative_id)
        except EditRefused as error:  # includes EditConflict: there is no map
            raise RunFailed("no_map", str(error)) from None

    def roles() -> dict[str, str]:
        found = refine_context.sources_of(repository, ingest, initiative_id)
        return {source.id: source.role for source in found}

    def live_ids(ctx: MapContext) -> list[str]:
        """The steps of the request that are still on the map and not rejected."""
        wanted = set(work.step_ids)
        return [s.id for s in ctx.steps if s.id in wanted and s.review != "rejected"]

    def collecting(ctx: RunContext) -> None:
        mapped = current_map()
        ids = live_ids(mapped)
        if not ids:
            raise RunFailed(
                "scope_gone",
                "None of the steps in this request is on the map any more. Nothing was asked.",
            )
        facts = refine_context.facts_for(mapped, ids, roles())
        chat = chats.read(initiative_id)
        work.rendered = ctx.render(
            PROMPT_ID,
            prompt_inputs(mapped, scope, ids, facts, chat, user_message_id, user_message),
        )

    def asking(ctx: RunContext) -> None:
        assert work.rendered is not None  # stage 1 ran and either set it or failed the run
        try:
            work.parsed, work.reply = asks.ask(
                ctx,
                work.rendered,
                max_tokens=MAX_TOKENS,
                unit="refine",
                check=_check_reply,
                failed=work.failed_asks,
            )
        except asks.AskFailed as error:
            raise asks.run_failure(PROMPT_ID, error) from None

    def checking(ctx: RunContext) -> None:
        assert work.rendered is not None and work.reply is not None
        rendered, reply = work.rendered, work.reply
        mapped = current_map()  # the map NOW: it may have changed while the model worked
        facts = refine_context.facts_for(mapped, live_ids(mapped), roles())
        # The prompt names no excluded terms of its own, so the product's default list applies.
        forbidden = rendered.forbidden_terms or DEFAULT_FORBIDDEN_TERMS
        first = chats.read(initiative_id).next_proposal_number()
        created_by = f"prompt:{rendered.prompt_id}@v{rendered.version}"
        run = VerifierRun()
        ids: list[str] = []
        offered: list[StoredProposal] = []
        findings: list[Finding] = []
        for position, item in enumerate(reply.proposals):
            proposal_id = f"p-{first + position}"
            ids.append(proposal_id)
            checked = check_proposal(
                mapped,
                facts,
                _op_of(item),
                proposal_id,
                forbidden=forbidden,
                run=run,
                at=clock(),
                created_by=created_by,
                run_id=ctx.run_id,
            )
            findings.extend(checked.findings)
            if checked.proposal is not None:
                title, detail = describe_proposal(mapped, checked.proposal)
                offered.append(
                    checked.proposal.model_copy(update={"title": title, "detail": detail})
                )
        if not ids:  # nothing to check: the verifiers ran over nothing, and the run says so
            run.run_over_nothing(*_VERIFIERS_OVER_NOTHING)
        question = (reply.needs_clarification or "").strip() or None
        findings.extend(
            reply_text_findings(
                {
                    "message": reply.message,
                    **({"needs_clarification": question} if question else {}),
                },
                forbidden,
                run,
            )
        )
        verified = set(ctx.account(rendered, ids, findings, ran=run.names))
        kept = [proposal for proposal in offered if proposal.id in verified]
        lines = [
            not_offered_line(_reasons(findings, proposal_id))
            for proposal_id in ids
            if proposal_id not in verified
        ]
        wording_failed = any(f.unit_ref in ("message", "needs_clarification") for f in findings)
        if wording_failed:
            question = None  # a question that failed the check is not offered either
        # Every proposal refused: the model's "I've proposed ..." is not shown, only the refusal
        # (M5 end-to-end check, O2). Its words stay on the run record. A question it asked stays.
        all_refused = bool(ids) and not kept
        if all_refused:
            shown = None if wording_failed else question
        else:
            shown = WORDING_FAILED if wording_failed else question or reply.message
        text = "\n\n".join([part for part in (shown, *lines) if part])
        result: dict[str, JsonValue] = {
            "offered": [{"id": p.id, "op": p.op, "title": p.title} for p in kept],
            "not_offered": len(ids) - len(kept),
            **(
                {"model_message": reply.message}
                if all_refused and not wording_failed and reply.message
                else {}
            ),
            "failed_asks": [
                {"call": a.call, "rule": a.rule, "detail": a.detail} for a in work.failed_asks
            ],
            "parameters": {
                "scope_step_ids": list(facts.scope_ids),
                "non_synthetic_sources": non_synthetic_sources,
                "live_ai_switch_on": switch_on,
                "prompt": f"{rendered.prompt_id} v{rendered.version}",
            },
        }
        ctx.keep_result(result, units=len(kept))
        at = clock()

        def add_reply(chat: ChatRecord) -> ChatRecord:
            return chat.with_message(
                ChatMessage(
                    id=chat.next_message_id(),
                    role="assistant",
                    text=text,
                    at=at,
                    proposals=kept,
                    clarification=question,
                    run_id=ctx.run_id,
                    prompt_id=rendered.prompt_id,
                    prompt_version=rendered.version,
                )
            )

        chats.update(initiative_id, add_reply)

    stages: tuple[tuple[str, Callable[[RunContext], None]], ...] = (
        (STAGE_COLLECTING, collecting),
        (STAGE_ASKING, asking),
        (STAGE_CHECKING, checking),
    )
    return PipelineDef(PIPELINE_ID, tuple(StageDef(name, run) for name, run in stages))


__all__ = [
    "MAP_RULES",
    "PIPELINE_ID",
    "PROMPT_ID",
    "WORDING_FAILED",
    "RefineReply",
    "build_refine_pipeline",
    "check_proposal",
    "describe_proposal",
    "history_lines",
    "op_from_stored",
    "prompt_inputs",
]
