"""Builders of the stored records of the analysis (M5 plan sections 2 R8, 3c and 5). No model call,
no file and no clock: the same inputs give the same record. The pipeline checks first; this module
only writes down what was checked.

Every live unit built here carries all six unit fields with a real value (source, location, basis,
confidence, provenance, verification) and the creator `prompt:<id>@v<N>`, origin "live", provenance
"Automated". The `Unit` model refuses "Not recorded" on a live unit, so a missing value cannot be
written by mistake.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] An evidence unit's basis is Stated (its words are the source's: the quote was found on the
  page) and its confidence is rule-derived and says so (`confidence_source: "rule"`): High for a
  unit read from the text layer, Low for a unit read from an image that no person has checked (the
  evidence rules' own definition of Low). The prompt returns no confidence for a unit.
- [P] A rejected unit is stored, with its id and the reasons in `flags`, and is never used by a
  later stage. Its confidence is Low.
- [P] A step whose cited units include an image-read unit that waits for a check is stored as
  `vision_spot_check_pending`; a step is `verified` only when every cited unit it rests on is a text
  unit, and `rejected` when a verifier rejected it.
- [P] A flow's verification follows its order unit: `verified` for a text unit, pending for an image
  unit. A flow whose order unit passed `order_source_present` has confidence High and one that was
  flagged for review has confidence Medium; both say `confidence_source: "rule"` (plan R8).
"""

from collections.abc import Mapping, Sequence
from typing import Final, Literal

from pydantic import JsonValue

from ai.verifiers.discover_units import force_vision_spot_check_pending
from ai.verifiers.findings import REJECT, REVIEW, Finding
from discover.stores import (
    CitedUnit,
    DisputeRecord,
    LaneRecord,
    OpenItemRecord,
    StageRecord,
)
from repository.models import Unit

PHASE: Final = "discover"
RULE: Final = "rule"
PRECEDENCE_NOT_PROVIDED: Final = "precedence not provided"
NOT_STATED_LANE: Final = "Not stated in source"
Confidence = Literal["High", "Medium", "Low"]


def rule_confidence(mode: str, verification: str) -> Confidence:
    """The confidence of an evidence unit, derived by rule (stored as `confidence_source: "rule"`).
    Low when a verifier rejected it, and Low while it is read from an image that no person has
    checked ("Low if only unchecked image-read units", spec 05 5.2); otherwise High. It is worked
    out again when a person's page check changes the unit's verification (M5 review, finding 10b).
    [P] A person-checked image-read unit takes the value a text unit has: the rule that made it Low
    no longer applies, and no other value has a rule behind it."""
    if verification == "rejected":
        return "Low"
    if mode == "vision" and verification != "verified_by_human":
        return "Low"
    return "High"


def creator(prompt_id: str, version: int) -> str:
    """The created_by value of an Automated unit: `prompt:<id>@v<N>` (M1 change request, item 2)."""
    return f"prompt:{prompt_id}@v{version}"


def flags_of(findings: Sequence[Finding]) -> list[JsonValue]:
    """A unit's findings as stored flags: the rule and the reason, never document text."""
    flags: list[JsonValue] = []
    for finding in findings:
        kind = "rejected" if finding.action == REJECT else "needs_review"
        flags.append({"kind": kind, "verifier": finding.verifier, "reason": finding.reason})
    return flags


def rejected(findings: Sequence[Finding]) -> bool:
    return any(finding.action == REJECT for finding in findings)


def reviewed(findings: Sequence[Finding]) -> bool:
    return any(finding.action == REVIEW for finding in findings)


def _unit(
    *,
    unit_id: str,
    kind: str,
    label: str,
    source_id: str,
    location: str,
    excerpt: str,
    basis: str,
    confidence: str,
    verification: str,
    flags: list[JsonValue],
    created_by: str,
    extra: Mapping[str, JsonValue],
) -> Unit:
    data: dict[str, JsonValue] = {
        "id": unit_id,
        "kind": kind,
        "label": label,
        "source_id": source_id,
        "location": location,
        "excerpt": excerpt,
        "basis": basis,
        "confidence": confidence,
        "provenance": "Automated",
        "verification": verification,
        "review": "not_reviewed",
        "phase": PHASE,
        "version": 1,
        "links": [],
        "flags": flags,
        "created_by": created_by,
        "origin": "live",
        "reviewed_by": None,
        "reviewed_at": None,
        "history": [],
        **extra,
    }
    return Unit.from_json(data)


live_unit = _unit
"""A stored live unit of any kind, with the six unit fields and the creator (the roles, rules and
RACI stages of M6b build theirs with it)."""


def rule_confidence_of(cited: Sequence[Unit]) -> Confidence:
    """The confidence of a unit built from other units, derived by rule (stored as
    `confidence_source: "rule"`): Low when every unit it rests on was read from an image that no
    person has checked (spec 05 5.2), and also when it rests on none; otherwise High."""
    if not cited or all(is_pending_image_unit(unit) for unit in cited):
        return "Low"
    return "High"


# --- evidence units -------------------------------------------------------------------------------


def build_evidence_unit(
    *,
    unit_id: str,
    source_id: str,
    page_no: int,
    quote: str,
    statement_kind: str,
    subject: str | None,
    variant: str | None,
    mode: Literal["text", "vision"],
    legal_reference: bool,
    line_index: int | None,
    from_arrow: bool,
    call_id: str,
    temp_id: str,
    run_id: str,
    created_by: str,
    findings: Sequence[Finding],
    call_pages: Sequence[int] = (),
) -> Unit:
    """An evidence unit as stored. The `kind` of the stored unit is "evidence_unit"; the model's own
    kind word is kept as `statement_kind` (plan section 5), so the two never collide."""
    if rejected(findings):
        verification = "rejected"
    else:
        verification = force_vision_spot_check_pending(mode, "verified")
    confidence = rule_confidence(mode, verification)
    return _unit(
        unit_id=unit_id,
        kind="evidence_unit",
        label=quote,
        source_id=source_id,
        location=f"p. {page_no}",
        excerpt=quote,
        basis="Stated",
        confidence=confidence,
        verification=verification,
        flags=flags_of(findings),
        created_by=created_by,
        extra={
            "page": str(page_no),
            "statement_kind": statement_kind,
            "subject": subject,
            "variant": variant,
            "mode": mode,
            "legal_reference": legal_reference,
            "line_index": line_index,
            "relation_from_arrow": from_arrow,
            "placement": None,
            "confidence_source": RULE,
            "call_id": call_id,
            "call_pages": list(call_pages),
            "temp_id": temp_id,
            "run_id": run_id,
        },
    )


def with_placement(unit: Unit, placement: Mapping[str, JsonValue]) -> Unit:
    """The unit with its placement on the capability map (p06), written whole so the Unit model
    checks it again. The unit's other fields are untouched."""
    data = unit.to_json()
    data["placement"] = dict(placement)
    return Unit.from_json(data)


def placement_record(
    *,
    l3_id: str | None,
    l3_confidence: str | None,
    l3_reason: str,
    l4_ids: Sequence[str],
    l4_confidence: str | None,
    unplaced_reason: str | None,
    map_version: str,
) -> dict[str, JsonValue]:
    """A placement in the keys the reference's own units use (l3_id, l4_ids, ...), with the map
    version it was made against (R9). A placement not made is not stored."""
    return {
        "l3_id": l3_id,
        "l3_confidence": l3_confidence,
        "l3_reason": l3_reason,
        "l4_ids": list(l4_ids),
        "l4_confidence": l4_confidence,
        "unplaced_reason": unplaced_reason,
        "tc": None,
        "map_version": map_version,
    }


# --- stages and lanes -----------------------------------------------------------------------------


def build_stage_record(
    *,
    stage_id: str,
    temp_id: str,
    name: str,
    name_origin: Literal["source wording", "HCLTech label"],
    basis: Literal["Stated", "Inferred"],
    confidence: Confidence,
    why: str,
    unit_ids: Sequence[str],
    findings: Sequence[Finding],
    created_by: str,
    run_id: str,
) -> StageRecord:
    return StageRecord(
        id=stage_id,
        temp_id=temp_id,
        name=name,
        name_origin=name_origin,
        basis=basis,
        confidence=confidence,
        why=why,
        unit_ids=list(unit_ids),
        verification="rejected" if rejected(findings) else "verified",
        reasons=[f"{f.verifier}: {f.reason}" for f in findings if f.action == REJECT],
        created_by=created_by,
        run_id=run_id,
    )


def build_lane_record(
    *,
    lane_id: str,
    temp_id: str,
    name: str,
    unit_ids: Sequence[str],
    findings: Sequence[Finding],
    created_by: str,
    run_id: str,
    aliases: Sequence[str] = (),
) -> LaneRecord:
    return LaneRecord(
        id=lane_id,
        temp_id=temp_id,
        name=name,
        unit_ids=list(unit_ids),
        aliases=list(aliases),
        verification="rejected" if rejected(findings) else "verified",
        reasons=[f"{f.verifier}: {f.reason}" for f in findings if f.action == REJECT],
        created_by=created_by,
        run_id=run_id,
    )


def build_dispute(topic: str, unit_ids: Sequence[str]) -> DisputeRecord:
    return DisputeRecord(topic=topic, unit_ids=list(unit_ids))


# --- steps and flows ------------------------------------------------------------------------------


def is_pending_image_unit(unit: Unit) -> bool:
    """An image-read unit that no person has checked."""
    extra = unit.model_extra or {}
    return extra.get("mode") == "vision" and unit.verification == "vision_spot_check_pending"


def step_verification(findings: Sequence[Finding], cited: Sequence[Unit]) -> str:
    """rejected when a verifier rejected the step; pending a spot check when it rests on any
    image-read unit that no person has checked; verified otherwise."""
    if rejected(findings):
        return "rejected"
    if any(is_pending_image_unit(unit) for unit in cited):
        return "vision_spot_check_pending"
    return "verified"


def build_step_unit(
    *,
    step_id: str,
    temp_id: str,
    label: str,
    first_unit: Unit | None,
    unit_ids: Sequence[str],
    basis: Literal["Stated", "Inferred"],
    confidence: Confidence,
    lane_name: str,
    lane_id: str | None,
    stage_name: str | None,
    stage_id: str | None,
    variant: str | None,
    position: Literal["placed", "floated"],
    dispute_note: str | None,
    is_control: bool,
    control_unit_id: str | None,
    question_hint: str | None,
    verification: str,
    findings: Sequence[Finding],
    run_id: str,
    created_by: str,
    is_decision: bool = False,
) -> Unit:
    """A process step. Its source, location and excerpt are those of the first unit it cites (the
    units behind it are in `unit_ids`). `lane` is the lane's name or "Not stated in source", and
    `lane_id` is None for a step with no named lane, so it is never counted as a handover end.
    A step that cites no unit that exists (`first_unit` None) has source, location and excerpt "Not
    stated in source" (the words FND-12 uses for what a person added) and is always rejected: it is
    stored so it is listed with its reason, never dropped (M5 review, finding 7)."""
    return _unit(
        unit_id=step_id,
        kind="process_step",
        label=label,
        source_id=first_unit.source_id if first_unit else NOT_STATED_LANE,
        location=first_unit.location if first_unit else NOT_STATED_LANE,
        excerpt=first_unit.excerpt if first_unit else NOT_STATED_LANE,
        basis=basis,
        confidence=confidence,
        verification=verification,
        flags=flags_of(findings),
        created_by=created_by,
        extra={
            "variant": variant,
            "lane": lane_name,
            "lane_id": lane_id,
            "stage": stage_name,
            "stage_id": stage_id,
            "unit_ids": list(unit_ids),
            "position": position,
            "dispute_note": dispute_note,
            "is_control": is_control,
            "control_unit_id": control_unit_id,
            "question_hint": question_hint,
            "is_decision": is_decision,
            "temp_id": temp_id,
            "run_id": run_id,
        },
    )


def build_flow_unit(
    *,
    from_step: str,
    to_step: str,
    flow_unit_id: str,
    order_unit: Unit,
    confidence: Literal["High", "Medium"],
    variant: str | None,
    run_id: str,
    created_by: str,
    basis: Literal["Stated", "Inferred"] = "Stated",
    label: str | None = None,
    is_return: bool = False,
) -> Unit:
    """A live flow (plan R8): the source and location of the order unit, its quote as the excerpt,
    basis Stated, or Inferred when the order was read from reading order and no unit states it
    (the unit then is the later step's own), confidence rule-derived, provenance Automated."""
    pending = is_pending_image_unit(order_unit)
    return _unit(
        unit_id=flow_unit_id,
        kind="process_flow",
        label=f"{from_step} → {to_step}",
        source_id=order_unit.source_id,
        location=order_unit.location,
        excerpt=order_unit.excerpt,
        basis=basis,
        confidence=confidence,
        verification="vision_spot_check_pending" if pending else "verified",
        flags=[],
        created_by=created_by,
        extra={
            "from_id": from_step,
            "to_id": to_step,
            "order_unit_id": order_unit.id,
            "flow_kind": "stated",
            "variant": variant,
            # Not "label": that name is the unit's own label ("ST-01 -> ST-02").
            "arrow_label": label,
            "is_return": is_return,
            "confidence_source": RULE,
            "run_id": run_id,
        },
    )


# --- open items -----------------------------------------------------------------------------------


def cited_units(unit_ids: Sequence[str], units: Mapping[str, Unit]) -> list[CitedUnit]:
    """Each cited unit with its source and location, so an item says where it is from."""
    return [
        CitedUnit(unit_id=uid, source_id=units[uid].source_id, location=units[uid].location)
        for uid in unit_ids
        if uid in units
    ]


def build_not_supplied_item(
    *,
    item_id: str,
    name: str,
    cited: Sequence[CitedUnit],
    disposition_proposal: Literal["Needed", "Decide"],
    why: str,
    created_by: str,
    run_id: str,
) -> OpenItemRecord:
    return OpenItemRecord(
        id=item_id,
        kind="Not Supplied",
        name=name,
        cited=list(cited),
        why=why,
        disposition_proposal=disposition_proposal,
        created_by=created_by,
        run_id=run_id,
    )


def build_difference_item(
    *,
    item_id: str,
    topic: str,
    cited: Sequence[CitedUnit],
    unit_a: str,
    unit_b: str,
    what_differs: str,
    precedence_note: str,
    severity_proposal: Confidence,
    severity_criteria: str,
    interpretation: str,
    created_by: str,
    run_id: str,
) -> OpenItemRecord:
    """A Difference. `current_per_precedence` is always "none" (the verifier
    `precedence_inputs_present` refuses anything else while no precedence is given), and the
    precedence is labelled "precedence not provided" (V6)."""
    return OpenItemRecord(
        id=item_id,
        kind="Difference",
        name=topic,
        cited=list(cited),
        unit_a=unit_a,
        unit_b=unit_b,
        what_differs=what_differs,
        current_per_precedence="none",
        precedence=PRECEDENCE_NOT_PROVIDED,
        precedence_note=precedence_note,
        severity_proposal=severity_proposal,
        severity_criteria=severity_criteria,
        interpretation=interpretation,
        created_by=created_by,
        run_id=run_id,
    )


__all__ = [
    "NOT_STATED_LANE",
    "PRECEDENCE_NOT_PROVIDED",
    "build_dispute",
    "build_difference_item",
    "build_evidence_unit",
    "rule_confidence",
    "rule_confidence_of",
    "build_flow_unit",
    "build_lane_record",
    "build_not_supplied_item",
    "build_stage_record",
    "build_step_unit",
    "cited_units",
    "creator",
    "flags_of",
    "live_unit",
    "is_pending_image_unit",
    "placement_record",
    "rejected",
    "reviewed",
    "step_verification",
    "with_placement",
]
