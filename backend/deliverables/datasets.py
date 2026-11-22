"""The sheets of every download (spec 07 5.4; M8): typed tables made from what is stored, by pure
functions. Same inputs, same sheets. A blank value is "Not recorded" and never an empty cell, a
zero or an example. A sheet that holds units carries the six columns every unit has (source ID and
location, basis, confidence, provenance, verification), filled from the stored unit or "Not
recorded". Counts on the cover are counted from the same rows the sheets hold, so a file's counts
equal the counts on the screen it came from (DLV-06)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from deliverables.rows import NOT_RECORDED
from design.schemas import LineOut, ProfileOut
from discover.findings_schemas import (
    CoverageState,
    EvidenceLine,
    GapsState,
    RoleOut,
    RolesState,
)
from discover.schemas import DiscoverState, Findings
from frame import tree
from frame.models import CapabilityNode
from repository.models import Unit

Cell = str | int
UNIT_COLUMNS = (
    "Source ID",
    "Location",
    "Basis",
    "Confidence",
    "Provenance",
    "Verification",
)


@dataclass(frozen=True)
class Sheet:
    name: str
    columns: tuple[str, ...]
    rows: tuple[tuple[Cell, ...], ...]


@dataclass(frozen=True)
class Cover:
    """What every file says about itself (DLV-06)."""

    initiative: str
    deliverable: str
    version: str
    status: str
    output_type: str
    mode: str
    #: A date only where one is recorded; otherwise "Not recorded".
    date: str
    counts: tuple[tuple[str, int], ...]
    layer: str
    handling: str | None


@dataclass(frozen=True)
class Built:
    cover: Cover
    sheets: tuple[Sheet, ...]


def text(value: str | None) -> str:
    return value if value is not None and value.strip() else NOT_RECORDED


def yes_no(flag: bool | None) -> str:
    return NOT_RECORDED if flag is None else "Yes" if flag else "No"


def joined(values: Sequence[str] | None) -> str:
    return "; ".join(values) if values else NOT_RECORDED


def number(value: int | None) -> Cell:
    return NOT_RECORDED if value is None else value


def unit_cells(unit: Unit | None) -> tuple[str, ...]:
    """The six unit columns from a stored unit; "Not recorded" for each when there is none."""
    if unit is None:
        return (NOT_RECORDED,) * len(UNIT_COLUMNS)
    return (
        text(unit.source_id),
        text(unit.location),
        text(unit.basis),
        text(unit.confidence),
        text(unit.provenance),
        text(unit.verification),
    )


# --- Frame ---------------------------------------------------------------------------------------


def hierarchy(nodes: Sequence[CapabilityNode]) -> Sheet:
    ordered = tree.tree_order(list(nodes))
    return Sheet(
        "Hierarchy",
        (
            "ID",
            "Level",
            "Name",
            "Parent ID",
            "Why",
            "Status",
            "Origin",
            "Source kind",
            *UNIT_COLUMNS,
        ),
        tuple(
            (
                node.id,
                node.level,
                text(node.name),
                text(node.parent_id),
                text(node.why),
                node.status,
                node.origin,
                node.source.kind,
                text(node.source.ref),
                text(node.source.location),
                node.basis,
                node.confidence,
                node.provenance,
                node.verification,
            )
            for node in ordered
        ),
    )


# --- Discover ------------------------------------------------------------------------------------


def sources(state: DiscoverState) -> Sheet:
    def pages(item_pages: int | None, recorded: str | None) -> Cell:
        if item_pages is not None:
            return item_pages
        return text(recorded)

    rows: list[tuple[Cell, ...]] = []
    for item in state.sources:
        coverage = item.coverage
        rows.append(
            (
                item.id,
                text(item.file_name),
                text(item.role),
                pages(item.pages, item.pages_recorded),
                NOT_RECORDED if coverage is None else coverage.read_as_text,
                NOT_RECORDED if coverage is None else coverage.read_from_images,
                NOT_RECORDED if coverage is None else coverage.cannot_be_read,
                number(item.size_bytes),
                text(item.added_at),
                yes_no(item.synthetic),
            )
        )
    return Sheet(
        "Sources",
        (
            "ID",
            "File",
            "Role",
            "Pages",
            "Read as text",
            "Read from images",
            "Cannot be read",
            "Size in bytes",
            "Added at",
            "Synthetic file",
        ),
        tuple(rows),
    )


def steps(findings: Findings, quotes: Mapping[str, str]) -> Sheet:
    stages = {stage.id: stage.name for stage in findings.stages}
    lanes = {lane.id: lane.name for lane in findings.lanes}
    rows: list[tuple[Cell, ...]] = []
    for step in findings.steps:
        rows.append(
            (
                step.id,
                text(step.label),
                text(stages.get(step.stage_id or "")),
                text(lanes.get(step.lane_id or "")),
                text(step.variant),
                yes_no(step.is_control),
                step.source_id,
                step.location,
                text(quotes.get(step.id)),
                step.basis,
                step.confidence,
                step.provenance,
                step.verification,
                step.review,
                joined(step.flag_words),
            )
        )
    return Sheet(
        "Steps",
        (
            "ID",
            "Step",
            "Stage",
            "Role",
            "Permit type",
            "Control point",
            "Source ID",
            "Location",
            "Quote",
            "Basis",
            "Confidence",
            "Provenance",
            "Verification",
            "Review",
            "Flags",
        ),
        tuple(rows),
    )


def process_sheets(findings: Findings) -> list[Sheet]:
    stage_sheet = Sheet(
        "Stages", ("ID", "Name"), tuple((s.id, text(s.name)) for s in findings.stages)
    )
    role_sheet = Sheet(
        "Roles",
        ("ID", "Name", "Permit type", "Stated in the source"),
        tuple(
            (lane.id, text(lane.name), text(lane.variant), yes_no(not lane.not_stated))
            for lane in findings.lanes
        ),
    )
    flow_sheet = Sheet(
        "Flows",
        ("From step", "To step", "Kind", "Removed", "Permit type", *UNIT_COLUMNS),
        tuple(
            (
                flow.from_id,
                flow.to_id,
                flow.kind,
                yes_no(flow.removed),
                text(flow.variant),
                text(flow.source_id),
                text(flow.location),
                flow.basis,
                flow.confidence,
                flow.provenance,
                flow.verification,
            )
            for flow in findings.flows
        ),
    )
    handover_sheet = Sheet(
        "Handovers",
        ("ID", "Permit type", "From role", "To role", "From step", "To step", "Backward"),
        tuple(
            (
                h.id,
                text(h.variant),
                text(h.from_lane),
                text(h.to_lane),
                text(h.from_step),
                text(h.to_step),
                yes_no(h.backward),
            )
            for h in findings.handovers
        ),
    )
    return [stage_sheet, role_sheet, flow_sheet, handover_sheet]


def coverage(state: CoverageState) -> Sheet:
    rows: list[tuple[Cell, ...]] = []
    for group in state.groups:
        for row in group.rows:
            rows.append(
                (
                    group.number,
                    text(group.name),
                    row.number,
                    row.id,
                    text(row.name),
                    row.level,
                    number(row.units),
                    number(row.steps),
                    text(row.status),
                )
            )
    return Sheet(
        "Map vs Evidence",
        (
            "Group number",
            "Group",
            "Number",
            "ID",
            "Capability",
            "Level",
            "Evidence units",
            "Steps",
            "Status",
        ),
        tuple(rows),
    )


def open_items(gaps: GapsState, units: Mapping[str, Unit]) -> Sheet:
    return Sheet(
        "Open Items",
        (
            "ID",
            "Type",
            "Priority",
            "Title",
            "In workshop questions",
            "Question ID",
            *UNIT_COLUMNS,
        ),
        tuple(
            (
                item.id,
                item.type,
                text(item.chip),
                text(item.title),
                yes_no(item.in_questions),
                text(item.question_id),
                *unit_cells(units.get(item.id)),
            )
            for item in gaps.items
        ),
    )


def questions(gaps: GapsState, units: Mapping[str, Unit]) -> Sheet:
    return Sheet(
        "Workshop Questions",
        (
            "No.",
            "ID",
            "Question",
            "Where it came from",
            "Priority",
            "Edited",
            "Open item ID",
            *UNIT_COLUMNS,
        ),
        tuple(
            (
                row.number,
                row.id,
                text(row.text),
                row.source_label,
                text(row.priority),
                yes_no(row.edited),
                text(row.item_id),
                *unit_cells(units.get(row.id)),
            )
            for row in gaps.questions
        ),
    )


def roles_sheets(
    state: RolesState,
    units: Mapping[str, Mapping[str, Unit]],
    responsibilities: Sequence[tuple[RoleOut, Sequence[EvidenceLine]]],
) -> list[Sheet]:
    """Roles, RACI (a permit type column, never a switcher), Responsibilities, Rules, Conflicts and
    Role Questions (spec 07 5.4). `units` holds the stored units by kind: role, raci_cell, rule,
    role_conflict."""
    role_units = units.get("role", {})
    cell_units = units.get("raci_cell", {})
    rule_units = units.get("rule", {})
    conflict_units = units.get("role_conflict", {})
    roles = Sheet(
        "Roles",
        (
            "ID",
            "Name",
            "Tier",
            "R",
            "A",
            "C",
            "I",
            "Responsibilities",
            "Rules",
            "Status",
            *UNIT_COLUMNS,
        ),
        tuple(
            (
                role.id,
                text(role.name),
                text(role.tier),
                role.counts.r,
                role.counts.a,
                role.counts.c,
                role.counts.i,
                role.responsibilities,
                role.rules,
                role.status,
                *unit_cells(role_units.get(role.id)),
            )
            for role in state.roles
        ),
    )
    names = {role.id: role.name for role in state.roles}
    raci: list[tuple[Cell, ...]] = []
    for row in state.rows:
        lead: tuple[Cell, ...] = (
            row.id,
            text(row.step_id),
            text(row.variant),
            text(row.label),
            text(row.foot),
            joined(list(row.flags)),
        )
        lettered = [(cell, letter) for cell in row.cells for letter in cell.letters]
        if not lettered:
            raci.append((*lead, *((NOT_RECORDED,) * 8), *unit_cells(None)))
            continue
        for cell, letter in lettered:
            unit = cell_units.get(letter.unit_id)
            raci.append(
                (
                    *lead,
                    text(names.get(cell.role_id)),
                    letter.letter,
                    letter.meaning,
                    letter.kind,
                    letter.review,
                    text(letter.quote),
                    text(letter.verb),
                    text(letter.note),
                    text(letter.source_id),
                    text(letter.location),
                    letter.basis,
                    letter.confidence,
                    text(unit.provenance if unit is not None else None),
                    text(unit.verification if unit is not None else None),
                )
            )
    raci_sheet = Sheet(
        "RACI",
        (
            "Row ID",
            "Step ID",
            "Permit type",
            "Step",
            "Row source",
            "Row flags",
            "Role",
            "Letter",
            "Meaning",
            "Kind",
            "Review",
            "Quote",
            "Source verb",
            "Note",
            *UNIT_COLUMNS,
        ),
        tuple(raci),
    )
    duties = Sheet(
        "Responsibilities",
        ("Role ID", "Role", "Text", "Source"),
        tuple(
            (role.id, text(role.name), text(line.text), text(line.foot))
            for role, lines in responsibilities
            for line in lines
        ),
    )
    rules = Sheet(
        "Rules",
        (
            "ID",
            "Type",
            "Statement",
            "Roles",
            "Permit types",
            "Must-Have (proposed)",
            "Must-Have status",
            "Criteria",
            "Trigger words",
            "Verify externally",
            "Requirement ID",
            *UNIT_COLUMNS,
        ),
        tuple(
            (
                rule.id,
                rule.rule_type,
                text(rule.statement),
                joined(rule.roles),
                joined(rule.variants),
                text(rule.must_have),
                text(rule.must_have_status),
                joined(rule.criteria),
                joined(rule.trigger_words),
                "Yes, verify externally" if rule.verify_externally else "No",
                text(rule.requirement_id),
                text(rule.source_id),
                text(rule.location),
                text(rule.basis),
                *unit_cells(rule_units.get(rule.id))[3:],
            )
            for rule in state.rules
        ),
    )
    conflicts = Sheet(
        "Conflicts",
        (
            "ID",
            "Topic",
            "Roles",
            "Permit types",
            "What the sources say",
            "Proposed reading",
            "Open item ID",
            "In workshop questions",
            *UNIT_COLUMNS,
        ),
        tuple(
            (
                conflict.id,
                text(conflict.topic),
                joined(conflict.roles),
                joined(conflict.variants),
                joined(conflict.says),
                text(conflict.interpretation),
                text(conflict.item_id),
                yes_no(conflict.in_questions),
                text(conflict.source_id),
                text(conflict.location),
                *unit_cells(conflict_units.get(conflict.id))[2:],
            )
            for conflict in state.conflicts
        ),
    )
    role_questions = Sheet(
        "Role Questions",
        ("Item ID", "Type", "Priority", "Title", "In workshop questions"),
        tuple(
            (q.item_id, q.type, text(q.priority), q.title, yes_no(q.in_questions))
            for q in state.role_questions
        ),
    )
    return [roles, raci_sheet, duties, rules, conflicts, role_questions]


# --- Design and validate -------------------------------------------------------------------------


def target(profile: ProfileOut) -> Sheet:
    return Sheet(
        "Target Solution",
        ("Field", "Value"),
        (
            ("Vendor", text(profile.vendor)),
            ("Product", text(profile.product)),
            ("Edition", text(profile.edition)),
            ("Version", text(profile.version)),
            ("Deployment", text(profile.deployment)),
            ("Where it stands", text(profile.stands)),
            ("Chosen from", text(profile.chosen_from)),
            ("Category", text(profile.category)),
        ),
    )


def fit_gap(lines: Sequence[LineOut]) -> Sheet:
    return Sheet(
        "Fit-Gap",
        (
            "Fit-gap ID",
            "Requirement ID",
            "Requirement",
            "Today",
            "Needed",
            "Must-Have (proposed)",
            "Disposition",
            "Gap type",
            "Target source",
            "Reading",
            "Local change",
            "Question",
            "Edited",
            "Rule ID",
            *UNIT_COLUMNS,
        ),
        tuple(
            (
                line.fg_id,
                line.req_id,
                text(line.description),
                text(line.today),
                text(line.needed),
                text(line.must_have_word),
                text(line.disposition),
                text(line.gap_type),
                text(line.target_source),
                text(line.reading),
                text(line.local_change),
                text(line.question),
                yes_no(line.edited),
                text(line.rule_id),
                text(line.source_id),
                text(line.location),
                text(line.basis),
                text(line.confidence),
                text(line.provenance),
                text(line.verification),
            )
            for line in lines
        ),
    )


def requirements(lines: Sequence[LineOut]) -> Sheet:
    return Sheet(
        "Requirements",
        (
            "Requirement ID",
            "Requirement",
            "Today",
            "Needed",
            "Must-Have (proposed)",
            "Rule ID",
            "Edited",
            *UNIT_COLUMNS,
        ),
        tuple(
            (
                line.req_id,
                text(line.description),
                text(line.today),
                text(line.needed),
                text(line.must_have_word),
                text(line.rule_id),
                yes_no(line.edited),
                text(line.source_id),
                text(line.location),
                text(line.basis),
                text(line.confidence),
                text(line.provenance),
                text(line.verification),
            )
            for line in lines
        ),
    )
