"""Connecting and disconnecting steps (M5 plan R8, R13; spec 05 DIS-14). Pure: the rules take the
map as it is stored (`MapContext`) and return the units to keep; nothing here reads a file, asks a
clock or writes.

The rules, each tested:
- A connection runs left to right: the target's stage is not earlier than the source's. A stage that
  is not stated cannot be compared, so it is not refused (the same as `derive.compute_handovers`,
  which says a flow runs backward only when both stages are stated). The sentences are the
  prototype's.
- Both ends exist, differ, are not rejected, are in the same variant and are not already connected.
- A flow a person adds is a `process_flow` unit: origin manual, provenance Manual, basis "Added by
  you", confidence High and rule-derived (`confidence_source: "rule"`), source "Not stated in
  source" with the reason when one was given, verified by a human. A stated flow (live) and a flow
  derived from the reference are removed by an EDIT that needs a reason kept in history; a flow the
  person added needs none, and is kept too: it is marked removed, with its history, and never
  deleted (M5 review, finding 11).
- The reference's loaded units are never rewritten: a derived flow a person removes becomes an
  overlay unit that names it (`removes`), and a flow a person adds is a stored unit the adapter
  also reads.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] A flow id is `FL-<from>-<to>`; when that id is held by a flow that was removed, the new flow
  gets `FL-<from>-<to>-M2`, `-M3` and so on, so no id is reused.
- [P] Taking away a person-added flow keeps its unit, marked removed, with one history entry. It
  asks for no reason, so the entry's note is "Taken away by the person who added it" unless one was
  given. Before, the unit was deleted and a later connection of the same two steps reused its id.
  Handovers and counts leave out a removed flow, as for any removed flow.
- [P] When a pair has several active flows (for example a stated one and an added one) all of them
  are removed together, and the reason is required if any of them is not person-added.
"""

from collections.abc import Callable, Sequence
from typing import Final

from pydantic import JsonValue

from app.actor import LOCAL_ACTOR
from app.services import review
from discover import ids, live_views
from discover.edit_errors import EditConflict, EditRefused
from discover.map_context import MapContext
from discover.reference_adapter import flow_key
from discover.stores import KIND_FLOW
from repository.clock import Clock
from repository.models import ADDED_BY_YOU, Unit

NOT_STATED_IN_SOURCE: Final = "Not stated in source"
PHASE: Final = "discover"

ORDER_CONNECT: Final = (
    "Flows run left to right across stages. Pick a step in the same or a later stage."
)
ORDER_PREVIOUS: Final = (
    "Flows run left to right. The previous step must be in the same or an earlier stage."
)
ORDER_NEXT: Final = "Flows run left to right. The next step must be in the same or a later stage."
NO_STEP: Final = "Choose a step that exists."
SELF_FLOW: Final = "A step cannot flow into itself."
REJECTED_STEP: Final = "Rejected steps cannot be connected."
OTHER_VARIANT: Final = "Steps in different variants cannot be connected."
ALREADY_CONNECTED: Final = "These two steps are already connected."
NOT_CONNECTED: Final = "These two steps are not connected."
TAKEN_AWAY: Final = "Taken away by the person who added it."
REASON_NEEDED: Final = "Removing a flow the documents show needs a reason. Nothing was changed."
NOT_CHANGED: Final = " Nothing was changed."


def manual_unit(
    *,
    unit_id: str,
    kind: str,
    label: str,
    extra: dict[str, JsonValue],
    at: str,
    actor: str = LOCAL_ACTOR,
) -> Unit:
    """A unit a person made: origin manual, provenance Manual, basis "Added by you", confidence High
    by rule, source and location "Not stated in source" (FND-12), verified by a human. Nobody has
    reviewed it yet, so its review is not reviewed and its history is empty."""
    return Unit.from_json(
        {
            "id": unit_id,
            "kind": kind,
            "label": label,
            "source_id": NOT_STATED_IN_SOURCE,
            "location": NOT_STATED_IN_SOURCE,
            "excerpt": "",
            "basis": ADDED_BY_YOU,
            "confidence": "High",
            "provenance": "Manual",
            "verification": "verified_by_human",
            "review": "not_reviewed",
            "phase": PHASE,
            "version": 1,
            "links": [],
            "flags": [],
            "created_by": actor,
            "origin": "manual",
            "reviewed_by": None,
            "reviewed_at": None,
            "history": [],
            "confidence_source": "rule",
            "added_at": at,
            **extra,
        }
    )


# --- the rules of a connection --------------------------------------------------------------------


def runs_left_to_right(ctx: MapContext, from_stage: str | None, to_stage: str | None) -> bool:
    """False only when both stages are stated and the target is earlier than the source."""
    start, end = ctx.stage_position(from_stage), ctx.stage_position(to_stage)
    return start is None or end is None or end >= start


def active_pair(ctx: MapContext, from_id: str, to_id: str) -> bool:
    return any(
        flow.from_id == from_id and flow.to_id == to_id and not flow.removed for flow in ctx.flows
    )


def check_connection(ctx: MapContext, from_id: str, to_id: str) -> None:
    """Raise EditRefused with the plain reason when the two steps cannot be connected."""
    start, end = ctx.step(from_id), ctx.step(to_id)
    if start is None or end is None:
        raise EditRefused(NO_STEP + NOT_CHANGED)
    if start.id == end.id:
        raise EditRefused(SELF_FLOW + NOT_CHANGED)
    if start.review == "rejected" or end.review == "rejected":
        raise EditRefused(REJECTED_STEP + NOT_CHANGED)
    if start.variant != end.variant:
        raise EditRefused(OTHER_VARIANT + NOT_CHANGED)
    if not runs_left_to_right(ctx, start.stage_id, end.stage_id):
        raise EditRefused(ORDER_CONNECT + NOT_CHANGED)
    if active_pair(ctx, from_id, to_id):
        raise EditConflict(ALREADY_CONNECTED + NOT_CHANGED)


def free_flow_id(from_id: str, to_id: str, taken: Sequence[str]) -> str:
    base = ids.flow_id(from_id, to_id)
    if base not in taken:
        return base
    number = 2
    while f"{base}-M{number}" in taken:
        number += 1
    return f"{base}-M{number}"


def build_manual_flow(
    *,
    from_id: str,
    to_id: str,
    variant: str | None,
    reason: str | None,
    taken_ids: Sequence[str],
    at: str,
) -> Unit:
    """A flow a person added (R8). The reason, when given, is kept on the unit."""
    note = (reason or "").strip() or None
    return manual_unit(
        unit_id=free_flow_id(from_id, to_id, taken_ids),
        kind=KIND_FLOW,
        label=f"{from_id} → {to_id}",
        at=at,
        extra={
            "from_id": from_id,
            "to_id": to_id,
            "flow_kind": "added",
            "variant": variant,
            "added_reason": note,
        },
    )


def add_flow(ctx: MapContext, from_id: str, to_id: str, *, at: str) -> list[Unit]:
    """The stored flow units after a person connects two steps, or the reason it cannot be done."""
    check_connection(ctx, from_id, to_id)
    start = ctx.step(from_id)
    variant = start.variant if start is not None else None
    flow = build_manual_flow(
        from_id=from_id,
        to_id=to_id,
        variant=variant,
        reason=None,
        taken_ids=[unit.id for unit in ctx.flow_units],
        at=at,
    )
    return [*ctx.flow_units, flow]


# --- removing a flow ------------------------------------------------------------------------------


def _is_pair(unit: Unit, from_id: str, to_id: str) -> bool:
    extra = live_views.extra_of(unit)
    return extra.get("from_id") == from_id and extra.get("to_id") == to_id


def _is_overlay_removal(unit: Unit) -> bool:
    return isinstance(live_views.extra_of(unit).get("removes"), str)


def _is_added(unit: Unit) -> bool:
    return live_views.extra_of(unit).get("flow_kind") == "added"


def _removal_overlay(
    from_id: str, to_id: str, variant: str | None, reason: str, taken: Sequence[str], at: str
) -> Unit:
    """The overlay unit that removes a flow derived from the reference. It is made with removed
    false and edited, so the reason and the earlier value are in its history as for any edit."""
    base = manual_unit(
        unit_id=free_overlay_id(from_id, to_id, taken),
        kind=KIND_FLOW,
        label=f"{from_id} → {to_id}",
        at=at,
        extra={
            "removes": flow_key(from_id, to_id),
            "from_id": from_id,
            "to_id": to_id,
            "variant": variant,
            "removed": False,
        },
    )
    return review.edit(base, {"removed": True}, reason, clock=lambda: at)


def free_overlay_id(from_id: str, to_id: str, taken: Sequence[str]) -> str:
    base = f"FLX-{from_id}-{to_id}"
    number = 1
    candidate = base
    while candidate in taken:
        number += 1
        candidate = f"{base}-{number}"
    return candidate


def remove_flow(
    ctx: MapContext, from_id: str, to_id: str, reason: str | None, *, at: str
) -> list[Unit]:
    """The stored flow units after a person removes the flow between two steps. Raises EditRefused
    when the steps are not connected, or when a flow the documents show has no reason."""
    active = [
        flow
        for flow in ctx.flows
        if flow.from_id == from_id and flow.to_id == to_id and not flow.removed
    ]
    if not active:
        raise EditRefused(NOT_CONNECTED + NOT_CHANGED)
    clean = (reason or "").strip()
    only_added = all(flow.kind == "added" for flow in active)
    if not only_added and not clean:
        raise EditRefused(REASON_NEEDED)
    clock: Clock = lambda: at  # noqa: E731 - a fixed time for one change, so entries agree
    kept: list[Unit] = []
    for unit in ctx.flow_units:
        already_removed = live_views.extra_of(unit).get("removed") is True
        if _is_overlay_removal(unit) or not _is_pair(unit, from_id, to_id) or already_removed:
            kept.append(unit)
        elif _is_added(unit):
            kept.append(_edit_removed(unit, clean or TAKEN_AWAY, clock))  # kept, marked removed
        else:
            kept.append(_edit_removed(unit, clean, clock))
    if any(flow.kind == "reference" for flow in active):
        start = ctx.step(from_id)
        kept.append(
            _removal_overlay(
                from_id,
                to_id,
                start.variant if start else None,
                clean,
                [unit.id for unit in ctx.flow_units],
                at,
            )
        )
    return kept


def _edit_removed(unit: Unit, reason: str, clock: Callable[[], str]) -> Unit:
    return review.edit(unit, {"removed": True}, reason, clock=clock)
