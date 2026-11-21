"""The Details panel of a step (M5b; spec 05 DIS-15 to DIS-18, 5.2). Pure: built from the stored
step, the map as stored and what the caller read around them (source file names, the capability
map's nodes, the open items); nothing here reads a file, asks a clock or writes.

A value that is not recorded stays None or reads "Not recorded" (non-negotiable 1). A check is shown
only if it really ran: the evidence units behind a step are stored only when their quote and
location checks passed, so those two are shown as passed; a check that flagged a step is shown as
the warning it is; a step that was added by a person, and a step of the reference initiative, record
no check, and `checks_recorded` says so.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] Provenance wording: the seven of spec 05 5.2, and two more where the spec is silent:
  "Automated, rejected by a check" for a step a verifier rejected, and "Accepted by you" for an
  accepted step of the reference initiative, whose provenance is not recorded (it is not known to
  be automated).
- [P] A capability path is written from the root: "<id> <name>" for each node down to the step's L3
  or L4, joined by " / "; a node the stored map no longer holds is written as its id.
- [P] A control point's reason is the note of the latest edit that changed the control flag.
"""

from collections.abc import Iterable, Mapping, Sequence

from discover import derive
from discover.live_views import extra_of, text
from discover.map_context import MapContext, person_control_answers
from discover.page_check import count_page, page_number
from discover.schemas import (
    NOT_NAMED,
    CheckOut,
    CommentOut,
    ControlPointDetail,
    EvidenceOut,
    FlowChipOut,
    HistoryOut,
    PageCheckState,
    StepDetails,
)
from discover.views import StepView
from frame.models import CapabilityNode
from repository.models import ADDED_BY_YOU, HistoryEntry, Unit

NOT_STATED: str = "Not stated in source"
NOT_RECORDED: str = "Not recorded"
NOT_IN_SOURCE: str = "Added by you, not in source"
IMAGE_CHECK_WARNING: str = "Read from an image, not yet checked by a person"


# --- words ----------------------------------------------------------------------------------------


def flag_words(flags: derive.ReviewFlags, open_item_ids: Sequence[str]) -> list[str]:
    """The words of a step's flags, in a stable order (spec 05 5.2)."""
    words: list[str] = []
    if flags.image_read_unchecked:
        words.append("Image Page to Check")
    if flags.inferred_low:
        words.append("Low Confidence")
    for item_id in open_item_ids:
        words.append("Outside the Map" if item_id.startswith("OM-") else f"Open Item {item_id}")
    return words


def basis_word(basis: str) -> str:
    return "Added by You" if basis == ADDED_BY_YOU else basis


def source_line(view: StepView, *, control: bool) -> str:
    """The card's source line: "S1, page 6"; "Added by you, not in source" for an added step; a
    control step starts "Control. "."""
    if view.added_by_person:
        return NOT_IN_SOURCE
    page = page_number(view.location)
    if not view.source_id:
        where = NOT_RECORDED
    elif page is not None:
        where = f"{view.source_id}, page {page}"
    elif view.location:
        where = f"{view.source_id}, {view.location}"
    else:
        where = view.source_id
    return f"Control. {where}" if control else where


def provenance_text(unit: Unit, view: StepView, flags: derive.ReviewFlags) -> str:
    """Where the step comes from, in the words of spec 05 5.2."""
    if unit.origin == "manual":
        return "Added by you, not stated in source"
    if view.review == "rejected":
        return "Rejected by you" if unit.review == "rejected" else "Automated, rejected by a check"
    if view.review == "edited":
        return "Edited by you"
    if flags.image_read_unchecked:
        return "Automated, pending a page check"
    if unit.provenance == NOT_RECORDED:
        return "Accepted by you" if view.review == "accepted" else NOT_RECORDED
    if view.review == "accepted":
        return "Automated, accepted by you"
    return "Automated, pending review" if flags.flagged else "Automated"


def review_label(view: StepView, flags: derive.ReviewFlags) -> str:
    if view.review == "rejected":
        return "Rejected"
    if view.review == "edited":
        return "Edited"
    if view.review == "accepted":
        return "Accepted"
    return "Not Reviewed" if flags.flagged else "No Issues Found"


# --- history --------------------------------------------------------------------------------------


def _history(unit: Unit) -> list[HistoryOut]:
    return [
        HistoryOut(
            at=entry.at,
            actor=entry.actor,
            action=entry.action,
            note=entry.note,
            review_before=entry.review_before,
            review_after=entry.review_after,
            before=entry.before,
            after=entry.after,
        )
        for entry in unit.history
    ]


def _edits(unit: Unit) -> list[HistoryEntry]:
    return [entry for entry in unit.history if entry.action == "edit"]


def original_label(unit: Unit) -> str | None:
    """The description before the first edit that changed it."""
    for entry in _edits(unit):
        if entry.before is not None and "label" in entry.before:
            value = entry.before["label"]
            return value if isinstance(value, str) else None
    return None


def edit_reason(unit: Unit) -> str | None:
    edits = _edits(unit)
    return edits[-1].note if edits else None


def _control_reason(unit: Unit) -> str | None:
    for entry in reversed(_edits(unit)):
        if entry.after is not None and "is_control" in entry.after:
            return entry.note
    return None


# --- parts ----------------------------------------------------------------------------------------


def capability_path_text(nodes: Mapping[str, CapabilityNode], l3_id: str, l4_id: str | None) -> str:
    """One path from the root, "<id> <name>" per node, joined by " / " (module note)."""
    names: list[str] = []
    seen: set[str] = set()
    node_id: str | None = l4_id or l3_id
    while node_id is not None and node_id not in seen:
        seen.add(node_id)
        node = nodes.get(node_id)
        names.append(f"{node_id} {node.name}" if node else node_id)
        node_id = node.parent_id if node else None
    return " / ".join(reversed(names))


def _lane_name(ctx: MapContext, view: StepView) -> str:
    for lane in ctx.lanes:
        if lane.id == view.lane_id and lane.variant in (None, view.variant):
            return lane.name
    return NOT_STATED


def _stage_name(ctx: MapContext, view: StepView) -> str:
    return next((stage.name for stage in ctx.stages if stage.id == view.stage_id), NOT_STATED)


def _evidence(
    unit: Unit, view: StepView, ctx: MapContext, files: Mapping[str, str | None]
) -> list[EvidenceOut]:
    if unit.origin == "manual":
        return []
    by_id = {item.id: item for item in ctx.evidence}
    cited = [by_id[uid] for uid in view.unit_ids or () if uid in by_id]
    if view.unit_ids is None:  # the reference file cites no unit: the step's own recorded text
        return [
            EvidenceOut(
                unit_id=None,
                source_id=unit.source_id or NOT_RECORDED,
                source_file=files.get(unit.source_id),
                page=page_number(unit.location),
                quote=unit.excerpt,
                line_index=None,
                relation_from_arrow=False,
                mode=None,
                verification=unit.verification,
            )
        ]
    found: list[EvidenceOut] = []
    for item in cited:
        extra = extra_of(item)
        index = extra.get("line_index")
        mode = extra.get("mode")
        found.append(
            EvidenceOut(
                unit_id=item.id,
                source_id=item.source_id,
                source_file=files.get(item.source_id),
                page=page_number(item.location),
                quote=item.excerpt,
                line_index=index
                if isinstance(index, int) and not isinstance(index, bool)
                else None,
                relation_from_arrow=extra.get("relation_from_arrow") is True,
                mode="text" if mode == "text" else "vision" if mode == "vision" else None,
                verification=item.verification,
            )
        )
    return found


def _checks(unit: Unit, view: StepView, ctx: MapContext) -> list[CheckOut]:
    by_id = {item.id: item for item in ctx.evidence}
    checks: list[CheckOut] = []
    if unit.verification == "rejected":
        for flag in unit.flags:
            if isinstance(flag, dict) and flag.get("kind") == "rejected":
                checks.append(CheckOut(ok=False, text=f"Failed a check: {_flag_text(flag)}"))
        return checks or [CheckOut(ok=False, text="Failed a check.")]
    done: set[tuple[str, str]] = set()
    waiting = False
    for uid in view.unit_ids or ():
        item = by_id.get(uid)
        if item is None or item.verification == "rejected":
            continue
        page = page_number(item.location)
        vision = extra_of(item).get("mode") == "vision"
        label = f"page {page}" if page is not None else item.location
        if (label, "vision" if vision else "text") not in done:
            done.add((label, "vision" if vision else "text"))
            checks.append(
                CheckOut(
                    ok=True,
                    text=f"Quote found in the transcription of {label}"
                    if vision
                    else f"Quote found on {label}",
                )
            )
            checks.append(CheckOut(ok=True, text="Location matches the source"))
        waiting = waiting or (vision and item.verification == "vision_spot_check_pending")
    if waiting:
        checks.append(CheckOut(ok=False, text=IMAGE_CHECK_WARNING))
    for flag in unit.flags:
        if isinstance(flag, dict) and flag.get("kind") == "needs_review":
            checks.append(CheckOut(ok=False, text=f"Needs review: {_flag_text(flag)}"))
    return checks


def _flag_text(flag: Mapping[str, object]) -> str:
    verifier, reason = flag.get("verifier"), flag.get("reason")
    parts = [part for part in (verifier, reason) if isinstance(part, str) and part]
    return ": ".join(parts) if parts else "a check"


def _page_checks(view: StepView, ctx: MapContext) -> list[PageCheckState]:
    by_id = {item.id: item for item in ctx.evidence}
    pages: list[tuple[str, int]] = []
    for uid in view.unit_ids or ():
        item = by_id.get(uid)
        if item is None or extra_of(item).get("mode") != "vision":
            continue
        page = page_number(item.location)
        if page is not None and (item.source_id, page) not in pages:
            pages.append((item.source_id, page))
    states: list[PageCheckState] = []
    for source_id, page in pages:
        count = count_page(ctx.evidence, source_id, page)
        states.append(
            PageCheckState(
                source_id=source_id,
                page=page,
                units_to_check=len(count.waiting),
                checked=not count.waiting and count.checked > 0,
            )
        )
    return states


def _chips(ctx: MapContext, view: StepView, *, incoming: bool) -> list[FlowChipOut]:
    chips: list[FlowChipOut] = []
    for flow in ctx.flows:
        if flow.removed or (flow.to_id if incoming else flow.from_id) != view.id:
            continue
        other = ctx.step(flow.from_id if incoming else flow.to_id)
        if other is None or other.review == "rejected" or other.variant != view.variant:
            continue
        start, end = (other, view) if incoming else (view, other)
        a, b = ctx.stage_position(start.stage_id), ctx.stage_position(end.stage_id)
        chips.append(
            FlowChipOut(
                step_id=other.id,
                label=other.label,
                kind=flow.kind,
                added_by_you=flow.kind == "added",
                backward=a is not None and b is not None and b < a,
            )
        )
    return chips


# --- the whole ------------------------------------------------------------------------------------


def build_details(
    *,
    unit: Unit,
    view: StepView,
    ctx: MapContext,
    files: Mapping[str, str | None],
    nodes: Mapping[str, CapabilityNode],
    open_item_ids: Sequence[str],
    linked: bool,
    control_path_names: Iterable[str],
) -> StepDetails:
    """The Details of one step. `linked` is whether the capability linking has run (what "Outside
    the Map" and the capability paths are computed from)."""
    flags = derive.review_flags(view, ctx.units, open_item_ids)
    rejected_by_check = unit.verification == "rejected"
    extra = extra_of(unit)
    comments = [
        CommentOut(at=entry.at, actor=entry.actor, text=entry.note or "")
        for entry in unit.history
        if entry.action == "comment" and not (entry.model_extra or {}).get("withdrawn")
    ]
    cited = view.unit_ids
    known = linked and cited is not None
    answers = person_control_answers((unit,))
    paths = (
        [
            capability_path_text(nodes, p.l3_id, p.l4_id)
            for p in derive.step_capability_paths(cited, ctx.units)
        ]
        if known
        else []
    )
    page_checks = _page_checks(view, ctx)
    added = unit.origin == "manual"
    confidence_source = extra.get("confidence_source")
    return StepDetails(
        id=unit.id,
        label=view.label,
        lane=_lane_name(ctx, view),
        lane_id=view.lane_id,
        stage=_stage_name(ctx, view),
        stage_id=view.stage_id,
        variant=view.variant or NOT_NAMED,
        basis=basis_word(unit.basis),
        confidence=unit.confidence,
        confidence_source="rule" if confidence_source == "rule" else None,
        provenance_text=provenance_text(unit, view, flags),
        verification=view.verification,
        review=view.review,
        review_label=review_label(view, flags),
        rejected_by_check=rejected_by_check,
        can_accept=not rejected_by_check and unit.review != "accepted",
        can_edit=not rejected_by_check,
        can_reject=view.review != "rejected",
        can_restore=unit.review == "rejected" and not rejected_by_check,
        can_reset=unit.review != "not_reviewed" or any(p.checked for p in page_checks),
        flags=flag_words(flags, open_item_ids),
        original_label=original_label(unit),
        edit_reason=edit_reason(unit),
        added_by_person=added,
        added_reason=text(extra, "added_reason") if added else None,
        control_point=ControlPointDetail(
            value=view.is_control,
            set_by_person=unit.id in answers,
            reason=_control_reason(unit) if unit.id in answers else None,
            path_names=list(control_path_names),
        ),
        evidence=_evidence(unit, view, ctx, files),
        flow_from=_chips(ctx, view, incoming=True),
        flow_to=_chips(ctx, view, incoming=False),
        capability_paths=paths,
        outside_the_map=derive.is_outside_the_map(cited, ctx.units) if known else None,
        roles=None,
        checks=[] if added or ctx.reference else _checks(unit, view, ctx),
        checks_recorded=not (added or ctx.reference),
        comments=comments,
        history=_history(unit),
        page_checks=page_checks,
    )


__all__ = [
    "NOT_IN_SOURCE",
    "basis_word",
    "build_details",
    "capability_path_text",
    "flag_words",
    "original_label",
    "provenance_text",
    "review_label",
    "source_line",
]
