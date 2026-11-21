"""Reviewing, editing and adding steps (M5 plan R2, R11, V10; spec 05 DIS-13, DIS-16, DIS-18;
spec 01 FND-11, FND-12). Pure: the rules take a stored step and the map as stored (`MapContext`) and
return the new unit or units; nothing here reads a file, asks a clock or writes. The review itself
is `app/services/review.py`: its history entries, its refusals, its actor "local". This module only
chooses which of its rules an action is and builds what the Process Map adds on top of it.

The rules, each tested:
- Accept, Reject, Restore, Reset and Comment are the review module's. A refusal of it is an
  EditConflict with its own plain sentence. A step a verifier rejected can be neither accepted nor
  edited, and cannot be restored.
- Edit needs a reason for any change and keeps the original values in history (the review module's
  `before`). What can be edited: the description (`label`), the role (lane), the stage and the
  control point (Yes or No). A lane or stage must be one of the data's, or "Not stated in source".
- Add Step (DIS-13): a description, a role, a stage and the reason it is missing from the documents;
  optional Comes After and Flows Into, each a left-to-right connection. A step is added together
  with its connections or not at all.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A lane or stage is given by its id; its exact name is also taken when no id matches. The
  words "Not stated in source" (or no value) say it is not stated.
- [P] An edited step stores lane and stage the way the step's own initiative stores them: a live
  step holds the name and the id (`lane`, `lane_id`, `stage`, `stage_id`); a reference step holds
  the id only, as the loader wrote it (`lane`, `stage`; an empty text is "not stated").
- [P] A control-point answer is stored as `is_control` with `control_by_person` true, so it is read
  as a person's Yes or No (R11) and not as the model's proposal.
- [P] A step added to the reference initiative must name its variant (taken from a step it connects
  to, else the request's), because the reference's lanes are per variant and its steps all have one.
- [P] A step a person adds gets `unit_ids` [] (it rests on no evidence unit), so it is computed as
  Outside the Map once the linking has run. That is true of it, and it is shown, not hidden.
- [P] The id of a new step is `ST-<next number>`: one more than the highest ST number in the
  initiative. A step is never deleted, so an id is never reused.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal

from pydantic import JsonValue

from app.services import review
from discover import ids, live_views
from discover.edit_errors import EditConflict, EditRefused
from discover.edit_flows import (
    NOT_CHANGED,
    NOT_STATED_IN_SOURCE,
    ORDER_NEXT,
    ORDER_PREVIOUS,
    REJECTED_STEP,
    build_manual_flow,
    manual_unit,
    runs_left_to_right,
)
from discover.map_context import MapContext
from discover.stores import KIND_STEP
from repository.clock import Clock
from repository.models import Unit

ReviewAction = Literal["accept", "reject", "restore", "reset"]
_STEP_ID: Final = re.compile(r"ST-(?P<number>[0-9]+)")

NO_LABEL: Final = "A step needs a description."
NO_REASON: Final = "A reason is required."
NO_ADD_REASON: Final = "A step you add needs the reason it is missing from the documents."
NO_LANE: Final = "Choose the role this step belongs to."
NO_STAGE: Final = "Choose the stage this step belongs to."
NO_VARIANT: Final = "Choose the variant this step belongs to."
VARIANTS_DIFFER: Final = "The steps you named are in different variants."
NOTHING_ADDED: Final = " Nothing was added."


# --- review ---------------------------------------------------------------------------------------


def apply_review(unit: Unit, action: ReviewAction, note: str | None, clock: Clock) -> Unit:
    """Accept, Reject, Restore or Reset a step by the review module's rules. Raises EditConflict
    with the module's own sentence when the rule refuses."""
    try:
        if action == "accept":
            return review.accept(unit, clock=clock)
        if action == "reject":
            return review.reject(unit, note, clock=clock)
        if action == "restore":
            return review.restore(unit, clock=clock)
        return review.reset(unit, clock=clock)
    except review.ReviewRuleViolation as error:
        raise EditConflict(str(error)) from None


def apply_comment(unit: Unit, text: str, clock: Clock) -> Unit:
    if not text.strip():
        raise EditRefused("A comment cannot be empty." + NOT_CHANGED)
    try:
        return review.comment(unit, text, clock=clock)
    except review.ReviewRuleViolation as error:
        raise EditConflict(str(error)) from None


# --- lane and stage -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Choice:
    """A lane or a stage as chosen: its id and name, both None when it is not stated."""

    id: str | None
    name: str | None


def _says_not_stated(value: str | None) -> bool:
    return (
        value is None
        or not value.strip()
        or value.strip().casefold() == (NOT_STATED_IN_SOURCE.casefold())
    )


def resolve_lane(ctx: MapContext, value: str | None, variant: str | None) -> Choice:
    """The lane a request names, within the step's variant. Raises EditRefused if it is none of the
    data's lanes (or more than one of them, when the variant is not known)."""
    if _says_not_stated(value):
        return Choice(None, None)
    wanted = (value or "").strip()
    pool = [lane for lane in ctx.lanes if variant is None or lane.variant in (None, variant)]
    found = [lane for lane in pool if lane.id == wanted] or [
        lane for lane in pool if lane.name.casefold() == wanted.casefold()
    ]
    if len({lane.id for lane in found}) > 1:
        raise EditRefused(NO_VARIANT + NOT_CHANGED)
    if not found:
        raise EditRefused("That role is not one of the roles of this map." + NOT_CHANGED)
    lane = found[0]
    return Choice(None, None) if lane.not_stated else Choice(lane.id, lane.name)


def resolve_stage(ctx: MapContext, value: str | None) -> Choice:
    if _says_not_stated(value):
        return Choice(None, None)
    wanted = (value or "").strip()
    found = [stage for stage in ctx.stages if stage.id == wanted] or [
        stage for stage in ctx.stages if stage.name.casefold() == wanted.casefold()
    ]
    if not found:
        raise EditRefused("That stage is not one of the stages of this map." + NOT_CHANGED)
    return Choice(found[0].id, found[0].name)


def _lane_fields(ctx: MapContext, lane: Choice) -> dict[str, JsonValue]:
    if ctx.reference:
        return {"lane": lane.id or ""}
    return {"lane": lane.name or NOT_STATED_IN_SOURCE, "lane_id": lane.id}


def _stage_fields(ctx: MapContext, stage: Choice) -> dict[str, JsonValue]:
    if ctx.reference:
        return {"stage": stage.id or ""}
    return {"stage": stage.name, "stage_id": stage.id}


# --- edit -----------------------------------------------------------------------------------------


def edit_changes(
    ctx: MapContext,
    unit: Unit,
    *,
    label: str | None,
    lane: str | None,
    stage: str | None,
    control_point: bool | None,
    given: frozenset[str],
) -> dict[str, JsonValue]:
    """The fields an edit changes. `given` names the fields the request carried, so an explicit null
    (not stated) is told apart from a field left out. Raises EditRefused for a bad value."""
    changes: dict[str, JsonValue] = {}
    variant = live_views.text(live_views.extra_of(unit), "variant")
    if "label" in given:
        if label is None or not label.strip():
            raise EditRefused(NO_LABEL + NOT_CHANGED)
        changes["label"] = " ".join(label.split())
    if "lane" in given:
        changes.update(_lane_fields(ctx, resolve_lane(ctx, lane, variant)))
    if "stage" in given:
        changes.update(_stage_fields(ctx, resolve_stage(ctx, stage)))
    if "control_point" in given and control_point is not None:
        changes["is_control"] = control_point
        changes["control_by_person"] = True
    return changes


def require_reason(reason: str) -> None:
    if not reason.strip():
        raise EditRefused(NO_REASON + NOT_CHANGED)


def apply_edit(unit: Unit, changes: Mapping[str, JsonValue], reason: str, clock: Clock) -> Unit:
    require_reason(reason)
    try:
        return review.edit(unit, changes, reason, clock=clock)
    except review.ReviewRuleViolation as error:
        raise EditConflict(str(error)) from None


# --- add a step -----------------------------------------------------------------------------------


def next_step_id(step_units: tuple[Unit, ...]) -> str:
    numbers = [
        int(match["number"]) for unit in step_units if (match := _STEP_ID.fullmatch(unit.id))
    ]
    return ids.step_id(max(numbers, default=0) + 1)


@dataclass(frozen=True, slots=True)
class AddedStep:
    step: Unit
    flows: tuple[Unit, ...]


def _linked(ctx: MapContext, other_id: str | None, side: str) -> tuple[str, str | None] | None:
    """The step a new step is to be connected to, as (id, stage id), or None if none was named."""
    if other_id is None or not other_id.strip():
        return None
    other = ctx.step(other_id.strip())
    if other is None:
        raise EditRefused(f"The {side} step {other_id.strip()} was not found." + NOTHING_ADDED)
    if other.review == "rejected":
        raise EditRefused(REJECTED_STEP + NOTHING_ADDED)
    return other.id, other.stage_id


def plan_add_step(
    ctx: MapContext,
    *,
    label: str,
    lane: str | None,
    stage: str | None,
    comes_after: str | None,
    flows_into: str | None,
    reason: str,
    variant: str | None,
    at: str,
) -> AddedStep:
    """The new step and its flows (DIS-13), or the plain reason it cannot be added. Everything is
    checked before anything is built, so a refusal leaves nothing."""
    text = " ".join(label.split())
    why = reason.strip()
    if not text:
        raise EditRefused(NO_LABEL + NOTHING_ADDED)
    if not why:
        raise EditRefused(NO_ADD_REASON + NOTHING_ADDED)
    before = _linked(ctx, comes_after, "previous")
    after = _linked(ctx, flows_into, "next")
    variants = {
        step.variant
        for step in (ctx.step(link[0]) for link in (before, after) if link is not None)
        if step is not None
    }
    if len(variants) > 1:
        raise EditRefused(VARIANTS_DIFFER + NOTHING_ADDED)
    named = variant.strip() if variant and variant.strip() else None
    if variants and named is not None and named not in variants:
        raise EditRefused(VARIANTS_DIFFER + NOTHING_ADDED)
    chosen_variant = next(iter(variants)) if variants else named
    if ctx.reference and chosen_variant is None:
        raise EditRefused(NO_VARIANT + NOTHING_ADDED)
    if lane is None or not lane.strip():
        raise EditRefused(NO_LANE + NOTHING_ADDED)
    if stage is None or not stage.strip():
        raise EditRefused(NO_STAGE + NOTHING_ADDED)
    place_lane = resolve_lane(ctx, lane, chosen_variant)
    place_stage = resolve_stage(ctx, stage)
    if before is not None and not runs_left_to_right(ctx, before[1], place_stage.id):
        raise EditRefused(ORDER_PREVIOUS + NOTHING_ADDED)
    if after is not None and not runs_left_to_right(ctx, place_stage.id, after[1]):
        raise EditRefused(ORDER_NEXT + NOTHING_ADDED)
    return _build(ctx, text, place_lane, place_stage, chosen_variant, why, before, after, at)


def _build(
    ctx: MapContext,
    label: str,
    lane: Choice,
    stage: Choice,
    variant: str | None,
    reason: str,
    before: tuple[str, str | None] | None,
    after: tuple[str, str | None] | None,
    at: str,
) -> AddedStep:
    step_id = next_step_id(ctx.step_units)
    extra: dict[str, JsonValue] = {
        "variant": variant,
        **_lane_fields(ctx, lane),
        **_stage_fields(ctx, stage),
        "unit_ids": [],
        "position": "placed",
        "is_control": None,
        "added_reason": reason,
    }
    if ctx.reference:
        extra["next"] = []  # the loaded steps' own shape, so the adapter reads the step as theirs
    step = manual_unit(unit_id=step_id, kind=KIND_STEP, label=label, extra=extra, at=at)
    taken = [unit.id for unit in ctx.flow_units]
    flows: list[Unit] = []
    pairs: list[tuple[str, str]] = []
    if before is not None:
        pairs.append((before[0], step_id))
    if after is not None:
        pairs.append((step_id, after[0]))
    for from_id, to_id in pairs:
        flow = build_manual_flow(
            from_id=from_id, to_id=to_id, variant=variant, reason=reason, taken_ids=taken, at=at
        )
        taken.append(flow.id)
        flows.append(flow)
    return AddedStep(step=step, flows=tuple(flows))


__all__ = [
    "AddedStep",
    "Choice",
    "apply_comment",
    "apply_edit",
    "apply_review",
    "edit_changes",
    "next_step_id",
    "plan_add_step",
    "require_reason",
    "resolve_lane",
    "resolve_stage",
]
