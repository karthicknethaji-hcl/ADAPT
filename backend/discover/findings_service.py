"""The service of the three findings tabs after the Process Map (M6a; spec 05 DIS-17, DIS-20 to
DIS-35).

Routes are thin and call this. A read changes nothing. A change goes through the one rule of the
Process Map: while the baseline is frozen every change is refused with one sentence
(`DiscoverService.ensure_editable`), and every change takes the initiative's one lock.

Everything here is Deterministic: no model runs in M6a. The reference initiative's data is read as
it
was loaded; a change to it keeps the recorded original in the unit's history (the M5 variance,
REF-09).

Not built in M6a, and said so on screen where it matters: extracting roles, rules and RACI for a
live
initiative (M6b), Refine on these tabs (M6c), Download (M8), the Requirements screen (M7).
"""

from collections.abc import Callable, Mapping, Sequence
from typing import Final, Literal

from pydantic import JsonValue

from discover import (
    bulk_review,
    coverage_read,
    findings_edits,
    gaps_read,
    live_views,
    roles_read,
    source_roles,
)
from discover.edit_errors import EditConflict
from discover.errors import DiscoverError
from discover.findings_refine_ops import QuestionsSnapshot, RolesSnapshot
from discover.findings_schemas import (
    BulkReviewResult,
    BulkSendResult,
    CellOut,
    CoverageDetails,
    CoverageState,
    GapsState,
    HighPriorityResult,
    Letter,
    OpenItemDetails,
    QuestionRow,
    RequirementOut,
    RoleDetails,
    RoleQuestionOut,
    RolesState,
    RowOut,
)
from discover.locks import initiative_lock
from discover.map_context import MapContext, load_live, load_reference
from discover.stores import KIND_EVIDENCE, DiscoverStore
from discover.views import ComputedItem
from frame.models import CapabilityNode
from frame.store import MapStore
from repository.clock import Clock, utc_now
from repository.errors import RecordNotFound
from repository.interface import Repository
from repository.models import InitiativeRecord, Unit

ROW_REVIEWS_RECORD: Final = "raci_row_reviews"
ORDER_RECORD: Final = gaps_read.ORDER_RECORD
KIND_OPEN_ITEM: Final = "open_item"
CANNOT_NOT_ANALYSED: Final = "The analysis has not built the process map yet."


class NoSuchFinding(DiscoverError):
    """A row, cell, role, rule, capability, open item or question that is not in this initiative."""

    def __init__(self, what: str) -> None:
        super().__init__(f"There is no such {what} in this initiative. Nothing was changed.")


def _bulk_result(
    action: Literal["accept", "reset"],
    dry_run: bool,
    outcome: bulk_review.BulkOutcome,
    flagged: int | None,
) -> BulkReviewResult:
    return BulkReviewResult(
        action=action,
        dry_run=dry_run,
        changed=len(outcome.changed),
        unit_ids=[unit.id for unit in outcome.changed],
        skipped_low=outcome.skipped_low,
        skipped_pending=outcome.skipped_pending,
        skipped_other=outcome.skipped_other,
        already=outcome.already,
        rows_left_flagged=flagged,
    )


class FindingsService:
    def __init__(
        self,
        repository: Repository,
        *,
        ensure_editable: Callable[[str], None],
        open_items_computed: Callable[[str], Sequence[ComputedItem]],
        clock: Clock = utc_now,
    ) -> None:
        self._repository = repository
        self._ensure_editable = ensure_editable
        self._computed = open_items_computed
        self._store = DiscoverStore(repository, clock=clock)
        self._maps = MapStore(repository)
        self._clock = clock

    # --- reading what is stored ---------------------------------------------------------------

    def _units(self, initiative_id: str, kind: str) -> list[Unit]:
        return self._repository.list_units(initiative_id, kind)

    def _record(self, initiative_id: str, name: str) -> JsonValue | None:
        try:
            return self._repository.read_records(initiative_id, name)
        except RecordNotFound as error:
            if error.what == "initiative":
                raise
            return None

    def _order(self, initiative_id: str) -> list[str]:
        raw = self._record(initiative_id, ORDER_RECORD)
        order = raw.get("order") if isinstance(raw, dict) else None
        return [item for item in order if isinstance(item, str)] if isinstance(order, list) else []

    def _reviewed_rows(self, initiative_id: str) -> frozenset[str]:
        raw = self._record(initiative_id, ROW_REVIEWS_RECORD)
        reviewed = raw.get("reviewed") if isinstance(raw, dict) else None
        return frozenset(reviewed) if isinstance(reviewed, dict) else frozenset()

    def _requirements(self, initiative_id: str) -> dict[str, str]:
        found: dict[str, str] = {}
        for unit in self._units(initiative_id, findings_edits.KIND_REQUIREMENT):
            for source in unit.model_extra.get("sources", []) if unit.model_extra else []:
                if isinstance(source, dict) and source.get("kind") == "rule":
                    rule = source.get("id")
                    if isinstance(rule, str):
                        found[rule] = unit.id
        return found

    @staticmethod
    def _framed(record: InitiativeRecord) -> frozenset[str]:
        frame = record.frame
        inputs = frame.get("inputs") if isinstance(frame, dict) else None
        who = inputs.get("who_for") if isinstance(inputs, dict) else None
        names = [name for name in who if isinstance(name, str)] if isinstance(who, list) else []
        return frozenset(name.strip().casefold() for name in names if name.strip())

    def _context(self, initiative_id: str, record: InitiativeRecord) -> MapContext | None:
        """The process map as stored, or None when there is none yet (nothing is made up)."""
        if record.reference:
            try:
                return load_reference(self._repository, initiative_id)
            except RecordNotFound as error:
                if error.what == "initiative":
                    raise
                return None
        if "assembled" not in self._store.read_state(initiative_id).completed:
            return None
        return load_live(self._repository, self._store, initiative_id)

    def _source_roles(
        self, initiative_id: str, record: InitiativeRecord
    ) -> Mapping[str, str | None]:
        if record.reference:
            return source_roles.REFERENCE_SOURCE_ROLES
        raw = self._record(initiative_id, "sources")
        entries = raw.get("sources") if isinstance(raw, dict) else raw
        roles: dict[str, str | None] = {}
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, dict) and isinstance(entry.get("id"), str):
                role = entry.get("role")
                roles[str(entry["id"])] = role if isinstance(role, str) else None
        return roles

    def _inputs(
        self,
        initiative_id: str,
        record: InitiativeRecord,
        made: Mapping[str, str] | None = None,
        *,
        with_evidence: bool = False,
    ) -> roles_read.RolesInputs:
        conflicts = self._units(initiative_id, roles_read.KIND_CONFLICT)
        return roles_read.RolesInputs(
            reference=record.reference,
            roles=self._units(initiative_id, roles_read.KIND_ROLE),
            responsibilities=self._units(initiative_id, roles_read.KIND_RESPONSIBILITY),
            authorities=self._units(initiative_id, roles_read.KIND_AUTHORITY),
            cells=self._units(initiative_id, roles_read.KIND_CELL),
            rules=self._units(initiative_id, roles_read.KIND_RULE),
            conflicts=conflicts,
            rows=self._record(initiative_id, roles_read.ROWS_RECORD),
            reviewed_rows=self._reviewed_rows(initiative_id),
            requirements=self._requirements(initiative_id),
            framed_names=self._framed(record),
            question_item_ids=frozenset(made or {}),
            conflict_items={unit.id: unit.id for unit in conflicts},
            evidence=(
                {unit.id: unit for unit in self._units(initiative_id, KIND_EVIDENCE)}
                if with_evidence
                else {}
            ),
        )

    # --- what Refine reads (M6c) ----------------------------------------------------------------

    def refine_roles_snapshot(self, initiative_id: str) -> RolesSnapshot:
        """The roles, rules and letters as Refine on the Roles tab needs them. Reads only."""
        record = self._repository.get_initiative(initiative_id)
        inputs = self._inputs(initiative_id, record)
        rows = roles_read.build_rows(inputs)
        pt: dict[str, str | None] = {}
        for entry in roles_read.row_records(inputs.rows):
            row_id, variant = entry.get("id"), entry.get("pt")
            if isinstance(row_id, str):
                pt[row_id] = variant if isinstance(variant, str) else None
        return RolesSnapshot(
            rows=rows,
            row_pt=pt,
            roles=inputs.roles,
            rules=inputs.rules,
            cells=inputs.cells,
            evidence={u.id: u for u in self._units(initiative_id, KIND_EVIDENCE)},
            source_roles={k: v or "" for k, v in self._source_roles(initiative_id, record).items()},
            profile_types=(),
        )

    def refine_questions_snapshot(self, initiative_id: str) -> QuestionsSnapshot:
        """The workshop questions and the open items as Refine on the Gaps tab needs them."""
        record = self._repository.get_initiative(initiative_id)
        questions = self._units(initiative_id, gaps_read.KIND_CLARIFICATION)
        items = self._gaps_items(initiative_id, record, self._rows_for_gaps(initiative_id, record))
        return QuestionsSnapshot(
            questions=questions,
            order=self._order(initiative_id),
            items=items,
            made=gaps_read.question_item_ids(questions),
            evidence={u.id: u for u in self._units(initiative_id, KIND_EVIDENCE)},
        )

    # --- Roles and RACI -------------------------------------------------------------------------

    def roles(self, initiative_id: str) -> RolesState:
        """The Roles and RACI tab (DIS-20 to DIS-27). Reads only."""
        record = self._repository.get_initiative(initiative_id)
        made = gaps_read.question_item_ids(self._units(initiative_id, gaps_read.KIND_CLARIFICATION))
        inputs = self._inputs(initiative_id, record, made, with_evidence=True)
        extracted = isinstance(inputs.rows, list) and bool(inputs.roles)
        if not extracted:
            return RolesState(
                extracted=False,
                reference=record.reference,
                cannot_extract_reason=self._cannot_extract(initiative_id, record),
                roles=[],
                rows=[],
                variants=[],
                coverage=None,
                needs_review=None,
                rules=[],
                conflicts=[],
                conflicts_note=None,
                role_questions=[],
                rule_types=[],
            )
        rows = roles_read.build_rows(inputs)
        rules = roles_read.build_rules(inputs)
        gaps = self._gaps_items(initiative_id, record, rows)
        return RolesState(
            extracted=True,
            reference=record.reference,
            cannot_extract_reason=None,
            roles=roles_read.build_roles(inputs, rows),
            rows=rows,
            variants=sorted({row.variant for row in rows if row.variant}),
            coverage=roles_read.coverage(rows),
            needs_review=sum(1 for row in rows if row.needs_review),
            rules=rules,
            conflicts=roles_read.build_conflicts(inputs),
            conflicts_note=None
            if record.reference
            else ("Not evaluated in live runs. Joint accountability is flagged in the matrix."),
            role_questions=[
                RoleQuestionOut(
                    item_id=item.id,
                    type=item.type,
                    priority=item.chip,
                    title=item.title,
                    in_questions=item.id in made,
                )
                for item in gaps
                if item.type in ("Role Gap", "Role Conflict")
            ],
            rule_types=roles_read.rule_types(rules),
        )

    def _cannot_extract(self, initiative_id: str, record: InitiativeRecord) -> str | None:
        if record.reference:
            return None
        if "assembled" not in self._store.read_state(initiative_id).completed:
            return CANNOT_NOT_ANALYSED
        return None

    def role_details(self, initiative_id: str, role_id: str) -> RoleDetails:
        record = self._repository.get_initiative(initiative_id)
        inputs = self._inputs(initiative_id, record)
        details = roles_read.role_details(inputs, roles_read.build_rows(inputs), role_id)
        if details is None:
            raise NoSuchFinding("role")
        return details

    def _cell_units(self, initiative_id: str, row_id: str, role_id: str) -> list[Unit]:
        record = self._repository.get_initiative(initiative_id)
        inputs = self._inputs(initiative_id, record)
        if not any(r.get("id") == row_id for r in roles_read.row_records(inputs.rows)):
            raise NoSuchFinding("row")
        if not any(role.id == role_id for role in inputs.roles):
            raise NoSuchFinding("role")
        return findings_edits.cell_units(inputs.cells, row_id, role_id)

    def _cell_out(self, initiative_id: str, row_id: str, role_id: str) -> CellOut:
        record = self._repository.get_initiative(initiative_id)
        inputs = self._inputs(initiative_id, record)
        for row in roles_read.build_rows(inputs):
            if row.id == row_id:
                for cell in row.cells:
                    if cell.role_id == role_id:
                        return cell
        return roles_read.build_cell(row_id, role_id, [])

    def review_cell(
        self, initiative_id: str, row_id: str, role_id: str, action: str, note: str | None
    ) -> CellOut:
        """Accept, Reject or Reset the letters of a cell (DIS-25)."""
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            units = self._cell_units(initiative_id, row_id, role_id)
            changed = findings_edits.review_cell(units, action, note, self._clock)
            self._replace(initiative_id, roles_read.KIND_CELL, changed)
            return self._cell_out(initiative_id, row_id, role_id)

    def comment_cell(self, initiative_id: str, row_id: str, role_id: str, text: str) -> CellOut:
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            units = self._cell_units(initiative_id, row_id, role_id)
            self._replace(
                initiative_id,
                roles_read.KIND_CELL,
                [findings_edits.comment_cell(units, text, self._clock)],
            )
            return self._cell_out(initiative_id, row_id, role_id)

    def edit_cell(
        self, initiative_id: str, row_id: str, role_id: str, letters: Sequence[str], reason: str
    ) -> CellOut:
        """Choose the letters of a cell and say why (DIS-25). The original stays in history."""
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            units = self._cell_units(initiative_id, row_id, role_id)
            record = self._repository.get_initiative(initiative_id)
            row = next(
                r
                for r in roles_read.row_records(self._inputs(initiative_id, record).rows)
                if r.get("id") == row_id
            )
            variant = row.get("pt")
            result = findings_edits.edit_cell(
                units,
                row_id=row_id,
                role_id=role_id,
                variant=variant if isinstance(variant, str) else None,
                letters=_letters(letters),
                reason=reason,
                at=self._clock(),
                clock=self._clock,
            )
            stored = self._units(initiative_id, roles_read.KIND_CELL)
            replaced = {unit.id: unit for unit in result.changed}
            merged = [replaced.get(unit.id, unit) for unit in stored]
            self._repository.replace_units(
                initiative_id, roles_read.KIND_CELL, [*merged, *result.added]
            )
            return self._cell_out(initiative_id, row_id, role_id)

    def set_row_reviewed(self, initiative_id: str, row_id: str, reviewed: bool) -> None:
        """Mark a flagged row reviewed, or take the mark back (the prototype's "Mark Row as
        Reviewed" and Undo)."""
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            record = self._repository.get_initiative(initiative_id)
            rows = roles_read.row_records(self._inputs(initiative_id, record).rows)
            if not any(r.get("id") == row_id for r in rows):
                raise NoSuchFinding("row")
            raw = self._record(initiative_id, ROW_REVIEWS_RECORD)
            current = raw.get("reviewed") if isinstance(raw, dict) else None
            marks: dict[str, JsonValue] = dict(current) if isinstance(current, dict) else {}
            if reviewed:
                marks[row_id] = {"by": "local", "at": self._clock()}
            else:
                marks.pop(row_id, None)
            self._repository.write_records(
                initiative_id, ROW_REVIEWS_RECORD, {"reviewed": dict(sorted(marks.items()))}
            )

    # --- Accept or mark reviewed, many at a time (BRV-01 to BRV-18) -----------------------------

    def review_shown(
        self,
        initiative_id: str,
        *,
        action: Literal["accept", "reset"],
        row_ids: Sequence[str],
        unit_ids: Sequence[str],
        stated_only: bool = False,
        dry_run: bool,
    ) -> BulkReviewResult:
        """Accept the letters of the rows the person sees, or put back the letters an earlier
        accept made (Undo). Rows stay as they are: a flagged row is never marked reviewed here."""
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            record = self._repository.get_initiative(initiative_id)
            inputs = self._inputs(initiative_id, record, with_evidence=True)
            cells = list(inputs.cells)
            if action == "reset":
                if bulk_review.ids_missing(unit_ids, cells):
                    raise NoSuchFinding("letter")
                chosen = set(unit_ids)
                outcome = bulk_review.reset_accepted(
                    [unit for unit in cells if unit.id in chosen], self._clock
                )
                flagged: int | None = None
            else:
                rows = {row.id: row for row in roles_read.build_rows(inputs)}
                if any(row_id not in rows for row_id in row_ids):
                    raise NoSuchFinding("row")
                shown = set(row_ids)
                outcome = bulk_review.accept_shown(
                    [
                        unit
                        for unit in cells
                        if live_views.text(live_views.extra_of(unit), "row_id") in shown
                        and not (stated_only and unit.basis == "Inferred")
                    ],
                    inputs.evidence,
                    self._clock,
                    skip_low_inferred=True,
                )
                flagged = sum(
                    1 for row_id in shown if rows[row_id].flags and not rows[row_id].reviewed_by_you
                )
            if not dry_run and outcome.changed:
                self._replace(initiative_id, roles_read.KIND_CELL, outcome.changed)
            return _bulk_result(action, dry_run, outcome, flagged)

    def review_many(
        self,
        initiative_id: str,
        *,
        kind: str,
        action: Literal["accept", "reset"],
        ids: Sequence[str],
        dry_run: bool,
    ) -> BulkReviewResult:
        """Mark roles (or rules) reviewed, or take the mark back. The unit is accepted and nothing
        it rests on or leads to changes (BRV-13)."""
        if kind not in (roles_read.KIND_ROLE, roles_read.KIND_RULE):
            raise ValueError(f"No bulk review for {kind}.")
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            record = self._repository.get_initiative(initiative_id)
            inputs = self._inputs(initiative_id, record, with_evidence=True)
            stored = list(inputs.roles if kind == roles_read.KIND_ROLE else inputs.rules)
            if bulk_review.ids_missing(ids, stored):
                raise NoSuchFinding("role" if kind == roles_read.KIND_ROLE else "rule")
            chosen = set(ids)
            units = [unit for unit in stored if unit.id in chosen]
            outcome = (
                bulk_review.reset_accepted(units, self._clock)
                if action == "reset"
                else bulk_review.accept_shown(
                    units, inputs.evidence, self._clock, skip_low_inferred=False
                )
            )
            if not dry_run and outcome.changed:
                self._replace(initiative_id, kind, outcome.changed)
            return _bulk_result(action, dry_run, outcome, None)

    def _replace(self, initiative_id: str, kind: str, changed: Sequence[Unit]) -> None:
        by_id = {unit.id: unit for unit in changed}
        stored = self._units(initiative_id, kind)
        self._repository.replace_units(
            initiative_id, kind, [by_id.get(unit.id, unit) for unit in stored]
        )

    # --- Send to requirements -------------------------------------------------------------------

    def send_to_requirements(self, initiative_id: str, rule_id: str) -> RequirementOut:
        """Make a requirement stub from a rule (DIS-28). A rule is sent once; sending it again says
        so and shows the requirement it already made."""
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            rules = self._units(initiative_id, roles_read.KIND_RULE)
            rule = next((r for r in rules if r.id == rule_id), None)
            if rule is None:
                raise NoSuchFinding("rule")
            existing = self._units(initiative_id, findings_edits.KIND_REQUIREMENT)
            made = self._requirements(initiative_id).get(rule_id)
            if made is not None:
                raise EditConflict(f"This rule was already sent as {made}. Nothing was changed.")
            unit = findings_edits.requirement_stub(existing, rule, self._clock())
            self._repository.replace_units(
                initiative_id, findings_edits.KIND_REQUIREMENT, [*existing, unit]
            )
            return _requirement_out(unit)

    def send_many_to_requirements(
        self, initiative_id: str, rule_ids: Sequence[str]
    ) -> BulkSendResult:
        """Send many rules at once (DIS-28). Every rule that has not been sent makes its requirement
        stub, in the order named, and all are saved together; a rule sent before is listed and left
        alone. An id that names no rule refuses the whole request so that nothing is half done."""
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            by_id = {r.id: r for r in self._units(initiative_id, roles_read.KIND_RULE)}
            missing = [rule_id for rule_id in dict.fromkeys(rule_ids) if rule_id not in by_id]
            if missing:
                raise NoSuchFinding("rule")
            sent_before = self._requirements(initiative_id)
            stored = self._units(initiative_id, findings_edits.KIND_REQUIREMENT)
            units = list(stored)
            made: list[Unit] = []
            already: list[str] = []
            for rule_id in dict.fromkeys(rule_ids):  # once each, in the order named
                if rule_id in sent_before:
                    already.append(rule_id)
                    continue
                unit = findings_edits.requirement_stub(units, by_id[rule_id], self._clock())
                units.append(unit)
                made.append(unit)
            if made:
                self._repository.replace_units(
                    initiative_id, findings_edits.KIND_REQUIREMENT, units
                )
            return BulkSendResult(sent=[_requirement_out(unit) for unit in made], already=already)

    # --- Map vs Evidence ------------------------------------------------------------------------

    def _nodes(self, initiative_id: str) -> list[CapabilityNode] | None:
        capability_map = self._maps.read_map(initiative_id)
        return None if capability_map is None else list(capability_map.nodes)

    def coverage(self, initiative_id: str) -> CoverageState:
        """Map vs Evidence (DIS-17, DIS-31, DIS-32). Reads only."""
        record = self._repository.get_initiative(initiative_id)
        ctx = self._context(initiative_id, record)
        linked = (not record.reference) and "linked" in self._store.read_state(
            initiative_id
        ).completed
        return coverage_read.build_coverage(
            self._nodes(initiative_id),
            self._units(initiative_id, KIND_EVIDENCE),
            source_roles.as_is_source_ids(self._source_roles(initiative_id, record)),
            ctx.steps if ctx is not None else None,
            linked=linked,
            computed=record.reference or linked,
            reference=record.reference,
        )

    def coverage_details(self, initiative_id: str, node_id: str) -> CoverageDetails:
        record = self._repository.get_initiative(initiative_id)
        ctx = self._context(initiative_id, record)
        nodes = self._nodes(initiative_id)
        linked = (not record.reference) and "linked" in self._store.read_state(
            initiative_id
        ).completed
        details = (
            None
            if nodes is None
            else coverage_read.coverage_details(
                nodes,
                self._units(initiative_id, KIND_EVIDENCE),
                source_roles.as_is_source_ids(self._source_roles(initiative_id, record)),
                ctx.steps if ctx is not None else None,
                node_id,
                linked=linked,
                computed=record.reference or linked,
            )
        )
        if details is None:
            raise NoSuchFinding("capability")
        return details

    # --- Gaps and Questions ---------------------------------------------------------------------

    def _gaps_items(
        self, initiative_id: str, record: InitiativeRecord, rows: Sequence[RowOut]
    ) -> list[gaps_read.Item]:
        evidence = {u.id: u for u in self._units(initiative_id, KIND_EVIDENCE)}
        questions = self._units(initiative_id, gaps_read.KIND_CLARIFICATION)
        items: list[gaps_read.Item] = []
        if record.reference:
            items += gaps_read.stored_reference_items(
                self._units(initiative_id, KIND_OPEN_ITEM), evidence, questions
            )
        else:
            raw = self._record(initiative_id, "open_items")
            entries = raw.get("items") if isinstance(raw, dict) else None
            items += gaps_read.stored_live_items(
                [e for e in entries if isinstance(e, dict)] if isinstance(entries, list) else []
            )
        ctx = self._context(initiative_id, record)
        labels = {step.id: step.label for step in ctx.steps} if ctx is not None else {}
        items += gaps_read.computed_items(self._computed(initiative_id), labels)
        items += gaps_read.not_evidenced_items(self.coverage(initiative_id))
        items += gaps_read.role_gap_item(rows)
        items += gaps_read.conflict_items(self._units(initiative_id, roles_read.KIND_CONFLICT))
        return gaps_read.ordered(items)

    def _rows_for_gaps(self, initiative_id: str, record: InitiativeRecord) -> list[RowOut]:
        inputs = self._inputs(initiative_id, record)
        return roles_read.build_rows(inputs) if isinstance(inputs.rows, list) else []

    def open_item_total(self, initiative_id: str) -> int | None:
        """The number of open items of an initiative: the ONE count Home, the Overview, Deliverables
        and the Gaps and Questions tab all show (M9; spec 05 D4: a computed Role Gap, Role Conflict,
        Not Read, Outside the Map or Not Evidenced item counts like a stored one). None for a live
        initiative whose analysis has not stored its items: nothing is recorded, which is not 0
        (FND-06). Reads only."""
        record = self._repository.get_initiative(initiative_id)
        if not record.reference and "items" not in self._store.read_state(initiative_id).completed:
            return None
        built = self._rows_for_gaps(initiative_id, record)
        return len(self._gaps_items(initiative_id, record, built))

    def gaps(self, initiative_id: str) -> GapsState:
        """Gaps and Questions (DIS-33 to DIS-35). Reads only."""
        record = self._repository.get_initiative(initiative_id)
        questions = self._units(initiative_id, gaps_read.KIND_CLARIFICATION)
        made = gaps_read.question_item_ids(questions)
        built = self._rows_for_gaps(initiative_id, record)
        items = self._gaps_items(initiative_id, record, built)
        rows = gaps_read.open_item_rows(items, made)
        notes: list[str] = []
        if not built:
            notes.append(
                "Roles, rules and RACI were not extracted, so no Role Gap or Role Conflict item "
                "is listed."
            )
        return GapsState(
            reference=record.reference,
            items=rows,
            types=[kind for kind in gaps_read.TYPE_ORDER if any(r.type == kind for r in rows)],
            questions=gaps_read.question_rows(questions, self._order(initiative_id)),
            high_count=len(gaps_read.high_priority(items)),
            notes=notes,
        )

    def item_details(self, initiative_id: str, item_id: str) -> OpenItemDetails:
        record = self._repository.get_initiative(initiative_id)
        items = self._gaps_items(initiative_id, record, self._rows_for_gaps(initiative_id, record))
        item = next((i for i in items if i.id == item_id), None)
        if item is None:
            raise NoSuchFinding("open item")
        return gaps_read.open_item_details(item)

    def _find_item(self, initiative_id: str, item_id: str) -> gaps_read.Item:
        record = self._repository.get_initiative(initiative_id)
        items = self._gaps_items(initiative_id, record, self._rows_for_gaps(initiative_id, record))
        item = next((i for i in items if i.id == item_id), None)
        if item is None:
            raise NoSuchFinding("open item")
        return item

    def _save_questions(
        self, initiative_id: str, units: Sequence[Unit], order: Sequence[str] | None = None
    ) -> None:
        self._repository.replace_units(initiative_id, gaps_read.KIND_CLARIFICATION, units)
        if order is not None:
            self._write_order(initiative_id, order)

    def _write_order(self, initiative_id: str, order: Sequence[str]) -> None:
        listed: list[JsonValue] = [*order]
        self._repository.write_records(initiative_id, ORDER_RECORD, {"order": listed})

    def _current_order(self, initiative_id: str, units: Sequence[Unit]) -> list[str]:
        return [u.id for u in gaps_read.ordered_questions(units, self._order(initiative_id))]

    def set_item_question(self, initiative_id: str, item_id: str, included: bool) -> GapsState:
        """Tick an open item to make it a workshop question, or untick it to take it back."""
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            item = self._find_item(initiative_id, item_id)
            units = self._units(initiative_id, gaps_read.KIND_CLARIFICATION)
            made = gaps_read.question_item_ids(units).get(item_id)
            if included and made is None:
                unit = findings_edits.new_question(
                    units,
                    gaps_read.seed_text(item),
                    item.chip if item.chip in ("High", "Medium", "Low") else None,
                    item_id,
                    self._clock(),
                )
                order = [*self._current_order(initiative_id, units), unit.id]
                self._save_questions(initiative_id, [*units, unit], order)
            elif not included and made is not None:
                kept = [u for u in units if u.id != made]
                order = [i for i in self._current_order(initiative_id, units) if i != made]
                self._save_questions(initiative_id, kept, order)
        return self.gaps(initiative_id)

    def add_high_priority(self, initiative_id: str) -> HighPriorityResult:
        """Add every item recorded as High that is not a question yet (DIS-34)."""
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            record = self._repository.get_initiative(initiative_id)
            items = gaps_read.high_priority(
                self._gaps_items(initiative_id, record, self._rows_for_gaps(initiative_id, record))
            )
            units = self._units(initiative_id, gaps_read.KIND_CLARIFICATION)
            made = gaps_read.question_item_ids(units)
            order = self._current_order(initiative_id, units)
            added, already = 0, 0
            for item in items:
                if item.id in made:
                    already += 1
                    continue
                unit = findings_edits.new_question(
                    units, gaps_read.seed_text(item), "High", item.id, self._clock()
                )
                units = [*units, unit]
                order.append(unit.id)
                added += 1
            if added:
                self._save_questions(initiative_id, units, order)
            return HighPriorityResult(added=added, already=already)

    def add_question(self, initiative_id: str, text: str, priority: str | None) -> GapsState:
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            units = self._units(initiative_id, gaps_read.KIND_CLARIFICATION)
            unit = findings_edits.new_question(units, text, priority, None, self._clock())
            order = [*self._current_order(initiative_id, units), unit.id]
            self._save_questions(initiative_id, [*units, unit], order)
        return self.gaps(initiative_id)

    def _question(self, units: Sequence[Unit], question_id: str) -> Unit:
        unit = next((u for u in units if u.id == question_id), None)
        if unit is None:
            raise NoSuchFinding("question")
        return unit

    def edit_question(
        self, initiative_id: str, question_id: str, text: str | None, priority: str | None
    ) -> QuestionRow:
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            units = self._units(initiative_id, gaps_read.KIND_CLARIFICATION)
            changed = findings_edits.edit_question(
                self._question(units, question_id), text, priority, self._clock
            )
            self._save_questions(
                initiative_id, [changed if u.id == question_id else u for u in units]
            )
        return next(q for q in self.gaps(initiative_id).questions if q.id == question_id)

    def move_question(self, initiative_id: str, question_id: str, direction: str) -> GapsState:
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            units = self._units(initiative_id, gaps_read.KIND_CLARIFICATION)
            self._question(units, question_id)
            order = findings_edits.moved(
                self._current_order(initiative_id, units), question_id, direction
            )
            self._write_order(initiative_id, order)
        return self.gaps(initiative_id)

    def remove_question(self, initiative_id: str, question_id: str) -> GapsState:
        with initiative_lock(initiative_id):
            self._ensure_editable(initiative_id)
            units = self._units(initiative_id, gaps_read.KIND_CLARIFICATION)
            unit = self._question(units, question_id)
            if unit.origin != "manual":
                raise EditConflict(
                    "A recorded question stays in the list. It can be edited and moved. "
                    "Nothing was changed."
                )
            order = [i for i in self._current_order(initiative_id, units) if i != question_id]
            self._save_questions(initiative_id, [u for u in units if u.id != question_id], order)
        return self.gaps(initiative_id)


def _letters(values: Sequence[str]) -> list[Letter]:
    wanted: list[Letter] = []
    for value in values:
        if value == "R":
            wanted.append("R")
        elif value == "A":
            wanted.append("A")
        elif value == "C":
            wanted.append("C")
        elif value == "I":
            wanted.append("I")
    return wanted


def _requirement_out(unit: Unit) -> RequirementOut:
    extra = live_views.extra_of(unit)
    detail = extra.get("must_have_detail")
    value = detail.get("rule_value") if isinstance(detail, dict) else None
    sources = extra.get("sources")
    rule = next(
        (
            source["id"]
            for source in (sources if isinstance(sources, list) else [])
            if isinstance(source, dict)
            and source.get("kind") == "rule"
            and isinstance(source.get("id"), str)
        ),
        "",
    )
    return RequirementOut(
        id=unit.id,
        rule_id=str(rule),
        statement=unit.label,
        source_id=unit.source_id,
        location=unit.location,
        must_have="Not recorded" if not isinstance(value, str) else f"{value} (proposed)",
        disposition="Not recorded",
    )
