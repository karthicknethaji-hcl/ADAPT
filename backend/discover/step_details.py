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


# --- the plain words of the checks ----------------------------------------------------------------

#: The one place a verifier's name becomes a sentence a consultant understands (M5 end-to-end
#: check, O1). Each entry is (the sentence when the check rejected the item, the sentence when it
#: asked for a review). It says what was checked and the result; a warning says what to do. A name
#: that is not here reads as `UNKNOWN_CHECK_WORDS`, never as the name. [P] The wording is a
#: proposal for Nethaji.
CHECK_WORDS: dict[str, tuple[str, str]] = {
    "schema_valid": (
        "The model's answer did not have the form the product requires, so it was not used.",
        "The model's answer had an unexpected form. Look at it before relying on it.",
    ),
    "quote_ok": (
        "The quoted text was not found on the cited page, or a quoted part was too short to "
        "prove it.",
        "A quoted part could not be matched to the page. Compare the quote with the page.",
    ),
    "words_ok": (
        "The words of the quote do not all appear on the cited page.",
        "Some words of the quote do not appear on the cited page. Compare it with the page.",
    ),
    "location_ok": (
        "The quote was not on the page the unit cites.",
        "The quote may not be on the page the unit cites. Open the page and look.",
    ),
    "id_resolves": (
        "The item refers to a record that does not exist.",
        "The item refers to a record that could not be found. Check what it points to.",
    ),
    "units_are_as_is_sources_only": (
        "The step cites a source that is not an As-Is source, so it cannot show today's practice.",
        "The step cites a source that is not an As-Is source. Check that it describes today's "
        "practice.",
    ),
    "label_is_substring_of_cited_unit": (
        "The step's description is not made of exact words from the quoted source text.",
        "The step's description leaves out a negation, a condition or a number that the source "
        "states. Compare it with the quote and edit it if the meaning changed.",
    ),
    "cut_keeps_negation": (
        "The step's description drops a negation that the source states.",
        'The step\'s description may drop a negation (for example a "not") that the source '
        "states. Compare it with the quote.",
    ),
    "lane_in_list": (
        "The role the step names is not one of the roles found in the sources.",
        "The role the step names is not one of the roles found in the sources. Check the role.",
    ),
    "stage_in_list": (
        "The stage the step names is not one of the stages found in the sources.",
        "The stage the step names is not one of the stages found in the sources. Check the stage.",
    ),
    "floated_has_no_order": (
        "The step was set aside as unplaced but also says what it follows, or gives no reason.",
        "The step's place in the order is disputed. Decide where it belongs.",
    ),
    "order_source_present": (
        "The order the step claims is not backed by a line that exists in the sources.",
        "The line cited for the order has no sequence word, numbering or connector, so it may "
        "not state an order. Check that the step really comes after the step before it.",
    ),
    "steps_account_for_units": (
        "A source step or arrow was left out without a reason.",
        "A source step or arrow was neither used nor listed as not placed. Check the steps.",
    ),
    "order_has_no_cycle": (
        "The steps follow each other in a loop.",
        "Some steps follow each other in a loop. Check the order.",
    ),
    "control_unit_cites_control_word": (
        "The control point is not backed by a line that states a control.",
        "The step is marked as a control point, but the line cited for it has no control word "
        "(such as check, approval or signature). Check that it really is a control.",
    ),
    "low_if_only_unchecked_vision": (
        "The step rests only on text read from an image that no person has checked, so its "
        "confidence should have been Low and the model said otherwise.",
        "The step rests only on text read from an image that no person has checked. Mark the "
        "page as checked once you have compared it with the image.",
    ),
    "mode_matches_page": (
        "The way the text was read does not match the kind of page it was read from.",
        "The way the text was read does not match the kind of page. Open the page and look.",
    ),
    "temp_ids_unique": (
        "The model gave two items the same working number, so the answer was not used.",
        "Two items had the same working number. Check both.",
    ),
    "unit_id_page_matches_location": (
        "The record's number names a different page from the one it cites.",
        "The record's number names a different page from the one it cites. Check the page.",
    ),
    "status_forced_to_vision_spot_check_pending_by_code": (
        "A text read from an image was not marked as waiting for a page check.",
        "A text read from an image is waiting for a page check. Open the page and compare.",
    ),
    "scope_scan_if_profile_sets_terms": (
        "The text holds a term this engagement excludes.",
        "The text holds a term this engagement excludes. Read it and decide.",
    ),
    "variant_appears_in_page_heading": (
        "The variant named for the item does not appear on its page.",
        "The variant named for the item does not appear on its page. Check the variant.",
    ),
    "subject_appears_in_page_text": (
        "The role named for the item does not appear on its page.",
        "The role named for the item does not appear on its page. Check the role.",
    ),
    "coverage_pages_accounted": (
        "A page was neither used nor listed as not read.",
        "A page was neither used nor listed as not read. Check the page list.",
    ),
    "lane_name_is_substring_of_a_cited_unit": (
        "The role name is not written in the source lines cited for it.",
        "The role name is not written in the source lines cited for it. Check the role.",
    ),
    "lane_aliases_are_in_cited_units": (
        "A second name given for a role is not written in the source lines cited.",
        "A second name given for a role is not written in the source lines cited for "
        "it, or already belongs to another role. Check the role.",
    ),
    "variant_names_are_unit_variants": (
        "A kind of work named for the items is not written in the lines cited for it.",
        "A kind of work named for the items is not written in the lines cited for it, "
        "or its wording already belongs to another kind. Check the kind.",
    ),
    "stage_source_wording_is_substring_of_a_cited_unit": (
        "The stage name, said to be the source's own wording, is not written in the lines cited.",
        "The stage name is said to be the source's own wording but is not written in the lines "
        "cited. Check the stage.",
    ),
    "stated_matches_source_wording": (
        "The stage is marked as stated in the source, but its name is not the source's wording.",
        "The stage is marked as stated in the source but its name may not be the source's "
        "wording. Check it.",
    ),
    "one_parent": (
        "The item was placed under more than one capability.",
        "The item was placed under more than one capability. Check the placement.",
    ),
    "units_accounted": (
        "A source line was left out or placed twice when the steps were linked to capabilities.",
        "A source line was left out or placed twice when linking to capabilities. Check the links.",
    ),
    "role_named_in_unit": (
        "The role is not named in the source lines cited for it.",
        "The role may not be named in the source lines cited for it. Check the role.",
    ),
    "signature_unit_is_field": (
        "A signature line cites a source line that is not a form field.",
        "A signature line cites a source line that may not be a form field. Check it.",
    ),
    "no_silent_merge": (
        "Two roles were merged although no source line says they are the same.",
        "Two roles may have been merged although no source line says they are the same.",
    ),
    "role_in_list": (
        "A letter names a role that is not in the list of roles.",
        "A letter names a role that may not be in the list of roles. Check the role.",
    ),
    "a_trigger_allowed": (
        "The source line given for a letter does not earn that letter.",
        "The source line given for a letter may not earn that letter. Check the letter.",
    ),
    "c_and_i_are_inferred": (
        "A Consulted or Informed letter is not marked as inferred from a verb.",
        "A Responsible or Accountable letter is marked as inferred. Check the letter.",
    ),
    "inferred_has_verb": (
        "An inferred letter has no verb or no confidence.",
        "An inferred letter may lack a verb or a confidence. Check the letter.",
    ),
    "verb_is_substring_of_cited_unit": (
        "The verb given for a letter is not in the source line cited.",
        "The verb given for a letter may not be in the source line cited. Check the letter.",
    ),
    "every_step_has_a_row": (
        "A step has no row in the matrix, or a row is for a step that is not there.",
        "A step may have no row in the matrix. Check the rows.",
    ),
    "statement_is_substring_of_cited_unit": (
        "The rule is not written in the words of the source lines cited.",
        "The rule may not be written in the words of the source lines cited. Check the rule.",
    ),
    "statement_is_complete_rule": (
        "The rule is a fragment: it starts or stops in the middle of a sentence, ends with a "
        "colon, or is only a topic or a label.",
        "The rule may be the middle of a sentence. Check that it reads as a complete rule.",
    ),
    "must_have_has_criteria": (
        "The Must-Have value does not match the criteria or the reason given.",
        "The Must-Have value may not match the criteria or the reason given. Check the rule.",
    ),
    "trigger_words_in_unit": (
        "A word given as the reason for a criterion is not in the source lines cited.",
        "A word given as the reason for a criterion may not be in the source lines. Check it.",
    ),
    "condition_in_unit": (
        "The condition of a rule is not written in the source lines cited.",
        "The condition of a rule may not be written in the source lines cited. Check the rule.",
    ),
    "actor_in_list": (
        "A rule names a role that is not in the list of roles.",
        "A rule names a role that may not be in the list of roles. Check the rule.",
    ),
    "type_in_profile_list": (
        "The type is not one the engagement profile lists.",
        "The type may not be one the engagement profile lists. Check the type.",
    ),
    "verify_externally_follows_unit": (
        "The Verify Externally mark does not follow the legal reference in the source lines.",
        "The Verify Externally mark may not follow the legal reference in the source lines.",
    ),
    "unit_ids_exist": (
        "A question cites a source line that does not exist.",
        "A question may cite a source line that does not exist. Check the question.",
    ),
    "duplicate_check": (
        "A question repeats one already in the list.",
        "A question may repeat one already in the list. Check the questions.",
    ),
    "l4_requires_l3": (
        "The item was placed on a lowest-level capability with no capability above it.",
        "The item was placed on a capability with no capability above it. Check the placement.",
    ),
    "two_distinct_units": (
        "The difference cites one source line twice instead of two different lines.",
        "The difference cites one source line twice. Check that two sources really differ.",
    ),
    "not_supplied_is_not_a_source": (
        "A document said to be missing is in fact among the supplied sources.",
        "A document said to be missing may be among the supplied sources. Check the sources.",
    ),
    "name_appears_in_cited_unit": (
        "The name the model gave does not appear in the source lines cited.",
        "The name the model gave does not appear in the source lines cited. Check the name.",
    ),
    "precedence_matches_table": (
        "Which source takes precedence disagrees with the order recorded for the sources.",
        "Which source takes precedence may disagree with the order recorded for the sources. "
        "Check it.",
    ),
    "precedence_inputs_present": (
        "A precedence was given although none was provided for the sources.",
        "A precedence was given although none was provided for the sources. Ignore it.",
    ),
    "targets_within_scope": (
        "The change touches something outside what you selected.",
        "The change touches something outside what you selected. Check the scope.",
    ),
    "label_unchanged": (
        "The change would alter a step's description, which is the source's own words.",
        "The change would alter a step's description. Check the step.",
    ),
    "evidence_unit_exists_if_present": (
        "The change cites a source line that does not exist or is not an As-Is source.",
        "The change cites a source line that could not be found. Check the citation.",
    ),
    "op_fields_consistent": (
        "The proposed change is missing details it needs, or carries details it should not.",
        "The proposed change is incomplete. Check it before applying.",
    ),
    "flow_runs_left_to_right": (
        "The flow would run from a later stage back to an earlier one.",
        "The flow would run from a later stage back to an earlier one. Check the order.",
    ),
    "refine_add_step_is_cited": (
        "An added step must cite an existing As-Is source line, and this one does not.",
        "The added step's citation could not be matched. Check it.",
    ),
    "forbidden_terms_absent": (
        "The text holds a term the product excludes.",
        "The text holds a term the product excludes. Read it and decide.",
    ),
    "map_rules": (
        "The change breaks a rule of the Process Map.",
        "The change may break a rule of the Process Map. Check it.",
    ),
}

UNKNOWN_CHECK_WORDS: tuple[str, str] = (
    "A check did not pass. The run record has the details.",
    "A check asked for a review. The run record has the details.",
)


def check_sentence(verifier: str, *, rejected: bool) -> str:
    """The plain sentence for a verifier's finding: what was checked and the result."""
    failed, review = CHECK_WORDS.get(verifier, UNKNOWN_CHECK_WORDS)
    return failed if rejected else review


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
    """A flag in plain words (M5 end-to-end check, O1): the sentence for its verifier, never the
    verifier's own name and never its raw reason, which names internal rules and ids."""
    verifier = flag.get("verifier")
    return check_sentence(
        verifier if isinstance(verifier, str) else "", rejected=flag.get("kind") == "rejected"
    )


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
                inferred=flow.basis == "Inferred",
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
    "CHECK_WORDS",
    "NOT_IN_SOURCE",
    "UNKNOWN_CHECK_WORDS",
    "basis_word",
    "build_details",
    "capability_path_text",
    "check_sentence",
    "flag_words",
    "original_label",
    "provenance_text",
    "review_label",
    "source_line",
]
