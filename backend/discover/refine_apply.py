"""Applying, and undoing, a Refine proposal on the Process Map (M5 plan sections 2 and 4; spec 05
DIS-13 to DIS-18; spec 02 AIS-18). Pure: the rules take the map as stored (`MapContext`) and return
the units to keep; nothing here reads a file, asks a clock or writes.

Every change goes through the edit modules the person's own edits use (`edit_steps`, `edit_flows`,
`review`), so history, flows and the handovers computed from them stay correct. A proposal that
passes a check is planned the same way an Apply plans it (a dry run), so what was offered is what
Apply does.

The history lines, exactly:
- reassign_lane and reassign_stage: the step's provenance and review are UNCHANGED; one history
  entry (action edit) says "Lane changed by an applied proposal" or "Stage changed by an applied
  proposal" and holds the fields before and after.
- add_flow: a `process_flow` unit that cites the evidence unit (its source and location), basis
  Stated, provenance Automated, confidence rule-derived (`confidence_source: "rule"`), review
  accepted; created by `prompt:p12.refine_process@v<N>`; history "Proposed in Refine, applied by
  you" (action accept).
- remove_flow: removed as the person's own removal is, with the proposal's reason as the note.
- add_step: a `process_step` unit that cites the evidence unit, label the exact words of it, basis
  Stated, provenance Automated shown as "Automated, accepted by you", confidence rule-derived;
  history "Proposed in Refine, applied by you" (action accept). Not Manual and not Edited.
- reject_step: the step is rejected with the proposal's reason (the review module's rule).
- add_comment: the comment is added (the review module's rule).

Undo puts the changed units back exactly as they were (every field, restored from the copy kept at
Apply); the Apply's history entry stays and an Undo entry is added after it. A unit the Apply made
is withdrawn as a recorded removal: an added flow is marked removed, an added step is rejected, and
the overlay a removal on the reference data made is taken away. A comment cannot be deleted from
history, so the comment's entry is marked withdrawn and stops showing as a comment.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The confidence of an applied `add_step` is: Low if the cited unit is read from an image that
  no person has checked (the evidence rules' own definition of Low), Medium if the label check
  flagged the label for review (what a cut dropped), else High. An applied `add_flow` is Medium,
  or Low for the same image case: no order check runs on a flow the model proposed, so High is
  never claimed.
- [P] The state of a step or flow when a proposal was offered (`fingerprint`) leaves comments out,
  because a comment changes nothing a proposal is about. Any other change to what the proposal
  touches, or to the unit it cites, makes Apply refuse in plain words.
- [P] An undone comment is marked with an extra field `withdrawn` on its own history entry; the
  entry, its time and its text stay.
- [P] The state Undo compares is every field and the whole history of the touched units, so a
  comment added to a step after its lane was changed by a proposal stops Undo (as the Frame chat
  stops Undo once anything is logged after it).
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Literal

from pydantic import JsonValue, ValidationError

from ai.verifiers.steps import label_is_substring_of_cited_unit
from app.actor import LOCAL_ACTOR
from app.services import review
from discover import assemble, edit_flows, edit_steps, live_views
from discover.edit_errors import EditConflict, EditRefused
from discover.map_context import MapContext
from discover.refine_store import AppliedChange, StoredProposal
from discover.stores import KIND_FLOW, KIND_STEP
from repository.clock import Clock
from repository.models import HistoryAction, HistoryEntry, Review, Unit

LANE_NOTE: Final = "Lane changed by an applied proposal"
STAGE_NOTE: Final = "Stage changed by an applied proposal"
APPLIED_NOTE: Final = "Proposed in Refine, applied by you"
NOT_CHANGED: Final = " Nothing was changed."
CANNOT_UNDO: Final = (
    "The steps or flows this proposal changed have been changed since, so it cannot be undone "
    "without undoing that too." + NOT_CHANGED
)
NO_LONGER_FITS: Final = (
    "The process map has changed since this was proposed, so it no longer fits." + NOT_CHANGED
)
UNREADABLE_BEFORE: Final = (
    "The step or flow as it was before this change cannot be read, so it cannot be undone."
    + NOT_CHANGED
)
REFERENCE_NO_ADD_STEP: Final = (
    "A step cannot be added to the loaded reference data from Refine." + NOT_CHANGED
)
ALREADY_THERE: Final = "{what} is already as proposed." + NOT_CHANGED

Confidence = Literal["High", "Medium", "Low"]


@dataclass(frozen=True, slots=True)
class Plan:
    """What Apply writes. `kind` is the kind of unit written, `after` every unit of that kind as it
    will be. `before_units` are the units of that kind the change alters or takes away, as they
    were; `created_ids` the units it makes."""

    kind: str
    after: tuple[Unit, ...]
    before_units: tuple[Unit, ...]
    created_ids: tuple[str, ...]

    @property
    def touched_ids(self) -> list[str]:
        return [*(unit.id for unit in self.before_units), *self.created_ids]


# --- history --------------------------------------------------------------------------------------


def with_entry(
    unit: Unit,
    *,
    action: HistoryAction,
    note: str | None,
    review_after: Review,
    at: str,
    updates: Mapping[str, JsonValue],
    before: dict[str, JsonValue] | None = None,
    after: dict[str, JsonValue] | None = None,
) -> Unit:
    """The unit with `updates` applied and one history entry added. Provenance is left as it is
    unless `updates` names it. The result is checked against the unit shape again."""
    entry = HistoryEntry(
        at=at,
        actor=LOCAL_ACTOR,
        action=action,
        note=note,
        review_before=unit.review,
        review_after=review_after,
        before=before,
        after=after,
    )
    data = unit.to_json()
    data.update(updates)
    data["review"] = review_after
    data["history"] = [item.model_dump(mode="json") for item in (*unit.history, entry)]
    try:
        return Unit.from_json(data)
    except ValidationError:
        raise EditRefused(
            "The change would not fit the unit shape, so it was not made." + NOT_CHANGED
        ) from None


def _accepted(unit: Unit, at: str) -> Unit:
    """A unit a person applied from a proposal: accepted by `local`, with the history line."""
    return with_entry(
        unit,
        action="accept",
        note=APPLIED_NOTE,
        review_after="accepted",
        at=at,
        updates={"reviewed_by": LOCAL_ACTOR, "reviewed_at": at},
    )


# --- fingerprints ---------------------------------------------------------------------------------


def _digest(value: JsonValue) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _step_state(unit: Unit | None) -> JsonValue:
    if unit is None:
        return None
    extra = live_views.extra_of(unit)
    return [
        unit.review,
        unit.verification,
        extra.get("lane"),
        extra.get("lane_id"),
        extra.get("stage"),
        extra.get("stage_id"),
        sum(1 for entry in unit.history if entry.action != "comment"),
    ]


def offer_fingerprint(ctx: MapContext, proposal: StoredProposal) -> str:
    """The state of what a proposal touches, now: each step it names, the active flows between the
    two ends of a flow, and the evidence unit it cites."""
    steps: dict[str, JsonValue] = {}
    for step_id in (proposal.step_id, proposal.from_step_id, proposal.to_step_id):
        if step_id is not None:
            steps[step_id] = _step_state(ctx.step_unit(step_id))
    state: dict[str, JsonValue] = {"steps": steps}
    if proposal.from_step_id is not None and proposal.to_step_id is not None:
        state["active_flows"] = sum(
            1
            for flow in ctx.flows
            if (flow.from_id, flow.to_id) == (proposal.from_step_id, proposal.to_step_id)
            and not flow.removed
        )
    if proposal.evidence_unit_id is not None:
        unit = next((u for u in ctx.evidence if u.id == proposal.evidence_unit_id), None)
        state["evidence"] = None if unit is None else [unit.review, unit.verification]
    return _digest(state)


def touched_fingerprint(units: Sequence[Unit], ids: Sequence[str]) -> str:
    """The state of the touched units: every field and the whole history of each, by id."""
    by_id = {unit.id: unit for unit in units}
    return _digest(
        {unit_id: None if unit_id not in by_id else by_id[unit_id].to_json() for unit_id in ids}
    )


# --- planning an Apply ----------------------------------------------------------------------------


def _clock(at: str) -> Clock:
    return lambda: at


def _step(ctx: MapContext, step_id: str | None) -> Unit:
    unit = None if step_id is None else ctx.step_unit(step_id)
    if unit is None:
        raise EditRefused("The step is not on the process map." + NOT_CHANGED)
    if not review.is_counted(unit):
        raise EditRefused("A rejected step cannot be changed." + NOT_CHANGED)
    return unit


def _plan_one_step(ctx: MapContext, changed: Unit) -> Plan:
    after = tuple(changed if unit.id == changed.id else unit for unit in ctx.step_units)
    before = tuple(unit for unit in ctx.step_units if unit.id == changed.id)
    return Plan(KIND_STEP, after, before, ())


def _reassign(ctx: MapContext, proposal: StoredProposal, at: str, *, lane: bool) -> Plan:
    unit = _step(ctx, proposal.step_id)
    view = ctx.step(unit.id)
    variant = view.variant if view is not None else None
    if lane:
        choice = edit_steps.resolve_lane(ctx, proposal.to_lane, variant)
        field, note = "lane", LANE_NOTE
    else:
        choice = edit_steps.resolve_stage(ctx, proposal.to_stage)
        field, note = "stage", STAGE_NOTE
    if choice.id is None:
        raise EditRefused(
            f"Choose a {'role' if lane else 'stage'} that is one of the data's own." + NOT_CHANGED
        )
    wanted = edit_steps.edit_changes(
        ctx,
        unit,
        label=None,
        lane=proposal.to_lane if lane else None,
        stage=None if lane else proposal.to_stage,
        control_point=None,
        given=frozenset({field}),
    )
    current = unit.to_json()
    changes = {key: value for key, value in wanted.items() if current.get(key) != value}
    if not changes:
        raise EditRefused(ALREADY_THERE.format(what="The step's " + ("role" if lane else "stage")))
    changed = with_entry(
        unit,
        action="edit",
        note=note,
        review_after=unit.review,
        at=at,
        updates=changes,
        before={key: current.get(key) for key in changes},
        after=dict(changes),
    )
    return _plan_one_step(ctx, changed)


def _reject(ctx: MapContext, proposal: StoredProposal, at: str) -> Plan:
    unit = _step(ctx, proposal.step_id)
    try:
        changed = review.reject(unit, proposal.reason, clock=_clock(at))
    except review.ReviewRuleViolation as error:
        raise EditConflict(str(error)) from None
    return _plan_one_step(ctx, changed)


def _comment(ctx: MapContext, proposal: StoredProposal, at: str) -> Plan:
    unit = _step(ctx, proposal.step_id)
    changed = edit_steps.apply_comment(unit, proposal.comment or "", _clock(at))
    return _plan_one_step(ctx, changed)


def _cited(ctx: MapContext, unit_id: str | None) -> Unit:
    unit = None if unit_id is None else next((u for u in ctx.evidence if u.id == unit_id), None)
    if unit is None:
        raise EditRefused("The cited evidence unit is not on the process map." + NOT_CHANGED)
    return unit


def _flow_confidence(cited: Unit) -> Confidence:
    return "Low" if assemble.is_pending_image_unit(cited) else "Medium"


def _add_flow(
    ctx: MapContext, proposal: StoredProposal, at: str, run_id: str, created_by: str
) -> Plan:
    from_id, to_id = proposal.from_step_id, proposal.to_step_id
    if from_id is None or to_id is None:
        raise EditRefused("A flow needs two steps." + NOT_CHANGED)
    edit_flows.check_connection(ctx, from_id, to_id)
    cited = _cited(ctx, proposal.evidence_unit_id)
    start = ctx.step(from_id)
    flow_id = edit_flows.free_flow_id(from_id, to_id, [unit.id for unit in ctx.flow_units])
    built = assemble.build_flow_unit(
        from_step=from_id,
        to_step=to_id,
        flow_unit_id=flow_id,
        order_unit=cited,
        confidence="Medium",
        variant=start.variant if start is not None else None,
        run_id=run_id,
        created_by=created_by,
    )
    marked = _marked(built, proposal, _flow_confidence(cited))
    flow = _accepted(marked, at)
    return Plan(KIND_FLOW, (*ctx.flow_units, flow), (), (flow.id,))


def _marked(unit: Unit, proposal: StoredProposal, confidence: Confidence) -> Unit:
    """The unit with its rule-derived confidence and the proposal it came from."""
    data = unit.to_json()
    data["confidence"] = confidence
    data["confidence_source"] = "rule"
    data["proposal_id"] = proposal.id
    try:
        return Unit.from_json(data)
    except ValidationError:
        raise EditRefused("The unit would not fit the unit shape." + NOT_CHANGED) from None


def _remove_flow(ctx: MapContext, proposal: StoredProposal, at: str) -> Plan:
    from_id, to_id = proposal.from_step_id, proposal.to_step_id
    if from_id is None or to_id is None:
        raise EditRefused("A flow needs two steps." + NOT_CHANGED)
    flows = edit_flows.remove_flow(ctx, from_id, to_id, proposal.reason, at=at)
    after = {unit.id: unit for unit in flows}
    before = tuple(
        unit
        for unit in ctx.flow_units
        if unit.id not in after or after[unit.id].to_json() != unit.to_json()
    )
    known = {unit.id for unit in ctx.flow_units}
    created = tuple(unit.id for unit in flows if unit.id not in known)
    return Plan(KIND_FLOW, tuple(flows), before, created)


def _step_confidence(cited: Unit, label: str) -> Confidence:
    if assemble.is_pending_image_unit(cited):
        return "Low"
    flagged = [
        finding
        for finding in label_is_substring_of_cited_unit(label, [cited.excerpt])
        if finding.action == "review"
    ]
    return "Medium" if flagged else "High"


def _add_step(
    ctx: MapContext, proposal: StoredProposal, at: str, run_id: str, created_by: str
) -> Plan:
    if ctx.reference:
        raise EditRefused(REFERENCE_NO_ADD_STEP)
    new = proposal.new_step
    if new is None:
        raise EditRefused("An added step needs its description and role." + NOT_CHANGED)
    cited = _cited(ctx, proposal.evidence_unit_id)
    label = " ".join(new.label.split())
    variant = live_views.text(live_views.extra_of(cited), "variant")
    lane = edit_steps.resolve_lane(ctx, new.lane, variant)
    if lane.id is None:
        raise EditRefused("Choose a role that is one of the data's own." + NOT_CHANGED)
    stage = edit_steps.resolve_stage(ctx, new.stage)
    built = assemble.build_step_unit(
        step_id=edit_steps.next_step_id(ctx.step_units),
        temp_id=proposal.id,
        label=label,
        first_unit=cited,
        unit_ids=[cited.id],
        basis="Stated",
        confidence="Medium",
        lane_name=lane.name or "",
        lane_id=lane.id,
        stage_name=stage.name,
        stage_id=stage.id,
        variant=variant,
        position="placed",
        dispute_note=None,
        is_control=False,
        control_unit_id=None,
        question_hint=None,
        verification=assemble.step_verification([], [cited]),
        findings=[],
        run_id=run_id,
        created_by=created_by,
    )
    step = _accepted(_marked(built, proposal, _step_confidence(cited, label)), at)
    return Plan(KIND_STEP, (*ctx.step_units, step), (), (step.id,))


def plan_apply(
    ctx: MapContext, proposal: StoredProposal, *, at: str, run_id: str, created_by: str
) -> Plan:
    """The units Apply writes for a proposal, or the plain reason it cannot be applied (EditRefused
    or EditConflict). Nothing is written and nothing is read."""
    match proposal.op:
        case "reassign_lane":
            return _reassign(ctx, proposal, at, lane=True)
        case "reassign_stage":
            return _reassign(ctx, proposal, at, lane=False)
        case "add_flow":
            return _add_flow(ctx, proposal, at, run_id, created_by)
        case "remove_flow":
            return _remove_flow(ctx, proposal, at)
        case "add_step":
            return _add_step(ctx, proposal, at, run_id, created_by)
        case "reject_step":
            return _reject(ctx, proposal, at)
        case "add_comment":
            return _comment(ctx, proposal, at)
    raise EditRefused("This kind of proposal cannot be applied." + NOT_CHANGED)  # pragma: no cover


def applied_record(plan: Plan, *, at: str) -> AppliedChange:
    """What Undo needs, taken from a plan that has been written."""
    touched = plan.touched_ids
    return AppliedChange(
        kind=plan.kind,
        before_units=[unit.to_json() for unit in plan.before_units],
        created_ids=list(plan.created_ids),
        touched_ids=touched,
        fingerprint_after=touched_fingerprint(plan.after, touched),
        at=at,
    )


# --- planning an Undo -----------------------------------------------------------------------------


def _review_state(value: JsonValue, default: Review) -> Review:
    if value == "not_reviewed":
        return "not_reviewed"
    if value == "accepted":
        return "accepted"
    if value == "edited":
        return "edited"
    if value == "rejected":
        return "rejected"
    return default


def _unit_back(
    before: Mapping[str, JsonValue],
    current: Unit | None,
    *,
    action: HistoryAction,
    note: str,
    at: str,
    withdraw_comment: bool,
) -> Unit:
    """The unit as it was before the Apply, with its history kept and an Undo entry added. A unit
    the Apply took away (`current` is None) is put back with its own history and the entry."""
    data = dict(before)
    kept: list[JsonValue] = (
        [entry.model_dump(mode="json") for entry in current.history]
        if current is not None
        else _history_of(before)
    )
    if withdraw_comment and current is not None:
        index = len(_history_of(before))
        marked = kept[index]
        if isinstance(marked, dict):
            kept[index] = {**marked, "withdrawn": True}
    now = current.to_json() if current is not None else {}
    changed = sorted(
        key
        for key, value in data.items()
        if current is not None and key not in ("history", "review") and now.get(key) != value
    )
    review_now: Review = current.review if current is not None else "rejected"
    entry = HistoryEntry(
        at=at,
        actor=LOCAL_ACTOR,
        action=action,
        note=note,
        review_before=review_now,
        review_after=_review_state(before.get("review"), review_now),
        before={key: now.get(key) for key in changed} or None,
        after={key: data[key] for key in changed} or None,
    )
    data["history"] = [*kept, entry.model_dump(mode="json")]
    try:
        return Unit.from_json(data)
    except ValidationError:
        raise EditConflict(UNREADABLE_BEFORE) from None


def _history_of(unit_json: Mapping[str, JsonValue]) -> list[JsonValue]:
    history = unit_json.get("history")
    return list(history) if isinstance(history, list) else []


def _withdrawn(unit: Unit, *, op: str, note: str, at: str) -> Unit | None:
    """A unit the Apply made, as a recorded removal; None when the unit is taken away instead."""
    if op == "add_flow":
        return with_entry(
            unit,
            action="edit",
            note=note,
            review_after=unit.review,
            at=at,
            updates={"removed": True},
            before={"removed": None},
            after={"removed": True},
        )
    if op == "add_step":
        return with_entry(
            unit,
            action="reject",
            note=note,
            review_after="rejected",
            at=at,
            updates={"reviewed_by": LOCAL_ACTOR, "reviewed_at": at},
        )
    return None  # the overlay a removal on the reference data made: nothing else records it


def plan_undo(proposal: StoredProposal, now: Sequence[Unit], *, at: str) -> list[Unit]:
    """Every unit of the proposal's kind as it is after Undo. Raises EditConflict when the touched
    units are no longer exactly as the Apply left them."""
    applied = proposal.applied
    if applied is None:
        raise EditConflict("This proposal has not been applied." + NOT_CHANGED)
    if touched_fingerprint(now, applied.touched_ids) != applied.fingerprint_after:
        raise EditConflict(CANNOT_UNDO)
    note = f"Undid proposal {proposal.id}, applied from Refine"
    action: HistoryAction = "restore" if proposal.op == "reject_step" else "edit"
    withdraw = proposal.op == "add_comment"
    before = {str(item.get("id")): item for item in applied.before_units}
    created = set(applied.created_ids)
    result: list[Unit] = []
    seen: set[str] = set()
    for unit in now:
        if unit.id in before:
            seen.add(unit.id)
            result.append(
                _unit_back(
                    before[unit.id],
                    unit,
                    action=action,
                    note=note,
                    at=at,
                    withdraw_comment=withdraw,
                )
            )
        elif unit.id in created:
            gone = _withdrawn(unit, op=proposal.op, note=note, at=at)
            if gone is not None:
                result.append(gone)
        else:
            result.append(unit)
    for unit_id, item in before.items():  # a unit the Apply took away is put back
        if unit_id not in seen:
            result.append(
                _unit_back(item, None, action=action, note=note, at=at, withdraw_comment=False)
            )
    return result


__all__ = [
    "ALREADY_THERE",
    "APPLIED_NOTE",
    "CANNOT_UNDO",
    "LANE_NOTE",
    "NO_LONGER_FITS",
    "STAGE_NOTE",
    "Plan",
    "applied_record",
    "offer_fingerprint",
    "plan_apply",
    "plan_undo",
    "touched_fingerprint",
    "with_entry",
]
