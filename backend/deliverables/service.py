"""The deliverables, the Overview, Decide and Deliver (spec 07; M8). Read-only: it reads the stores
and the other modules' own screen states, so a count here equals the count on the screen it names,
and it stores nothing and calls no model. A state that cannot be read leaves its field None, which
the screens word "Not recorded"; it never becomes a zero."""

from collections.abc import Callable

from ai.runs import RunService
from app.schemas import HomeEntry
from app.services.initiatives import InitiativeService
from app.services.origin import has_live_content
from deliverables import activity, overview, previews
from deliverables.facts import ArtefactFacts, read_facts
from deliverables.rows import LAYER, Contents, Staleness, build_rows
from deliverables.schemas import (
    DecideState,
    DecisionOut,
    DeliverablesState,
    DeliverState,
    OverviewState,
)
from design.schemas import DesignStateOut
from design.service import DesignService
from discover.findings_schemas import RolesState
from discover.findings_service import FindingsService
from discover.schemas import DiscoverState
from discover.service import DiscoverService
from repository.errors import RepositoryError
from repository.interface import Repository
from repository.models import InitiativeRecord

RECENT = 5
ROLES_NOT_EVALUATED = "Role conflicts are not evaluated for this initiative."


def _safe[T](read: Callable[[], T], failed: list[str] | None = None, name: str = "") -> T | None:
    """A read that may fail on a stored file: None, so the field reads "Not recorded". A failure is
    named in `failed` when the caller keeps one, so a screen never reads it as "nothing there"."""
    try:
        return read()
    except RepositoryError:
        if failed is not None and name:
            failed.append(name)
        return None


def _badge(record: InitiativeRecord) -> str | None:
    return "reference" if record.reference else "synthetic" if record.synthetic else None


class DeliverableService:
    def __init__(
        self,
        repository: Repository,
        initiatives: InitiativeService,
        runs: RunService,
        discover: DiscoverService,
        findings: FindingsService,
        design: DesignService,
    ) -> None:
        self._repository = repository
        self._initiatives = initiatives
        self._runs = runs
        self._discover = discover
        self._findings = findings
        self._design = design

    # --- reads of the screens' own states, only where there is something to read -------------

    def _discover_state(
        self, record: InitiativeRecord, facts: ArtefactFacts, failed: list[str] | None = None
    ) -> DiscoverState | None:
        if not (facts.sources or facts.evidence_units):
            return None
        return _safe(lambda: self._discover.state(record.id), failed, "Discover")

    def _design_state(
        self, record: InitiativeRecord, facts: ArtefactFacts, failed: list[str] | None = None
    ) -> DesignStateOut | None:
        if not (facts.generated or facts.target or facts.requirements):
            return None
        return _safe(lambda: self._design.state(record.id), failed, "Design and Validate")

    def _roles_state(
        self, record: InitiativeRecord, facts: ArtefactFacts, failed: list[str] | None = None
    ) -> RolesState | None:
        if not facts.roles:
            return None
        return _safe(lambda: self._findings.roles(record.id), failed, "Roles and RACI")

    # --- Deliverables -------------------------------------------------------------------------

    def state(self, initiative_id: str) -> DeliverablesState:
        record = self._repository.get_initiative(initiative_id)
        facts = read_facts(self._repository, record)
        discover = self._discover_state(record, facts)
        design = self._design_state(record, facts)
        roles = self._roles_state(record, facts)
        coverage = (
            _safe(lambda: self._findings.coverage(record.id)) if facts.evidence_units else None
        )
        findings = discover.findings if discover is not None else None
        contents = Contents(
            pages=discover.totals.pages if discover is not None else None,
            steps=(
                sum(1 for step in findings.steps if step.review != "rejected")
                if findings is not None
                else None
            ),
            stages=len(findings.stages) if findings is not None else None,
            lanes=len(findings.lanes) if findings is not None else None,
            capabilities_checked=(
                sum(group.total for group in coverage.groups) if coverage is not None else None
            ),
            open_items=_safe(lambda: self._findings.open_item_total(record.id)),
            raci_rows=len(roles.rows) if roles is not None else None,
            roles=len(roles.roles) if roles is not None else None,
            fit_gap_lines=len(design.lines) if design is not None else None,
        )
        staleness = Staleness(
            discover=discover.stale.stale if discover is not None else None,
            design=design.stale.stale if design is not None else None,
        )
        rows = build_rows(facts, contents, staleness)
        return DeliverablesState(
            initiative_id=record.id,
            name=record.name,
            badge="reference" if record.reference else "synthetic" if record.synthetic else None,
            live=has_live_content(self._repository, record.id),
            rows=rows,
            ready_count=sum(1 for row in rows if row.ready),
            layer=LAYER,
        )

    # --- Overview -----------------------------------------------------------------------------

    @staticmethod
    def _decisions(
        facts: ArtefactFacts,
        discover: DiscoverState | None,
        design: DesignStateOut | None,
        roles: RolesState | None,
    ) -> tuple[list[DecisionOut], list[str]]:
        found: list[DecisionOut] = []
        not_evaluated: list[str] = []
        if facts.capability_map is not None and not facts.map_confirmed:
            found.append(DecisionOut(text="Confirm the baseline", path="frame"))
        if discover is not None:
            if discover.unread.has_unreadable and not discover.unread.acknowledged:
                found.append(
                    DecisionOut(
                        text="Acknowledge the pages that could not be read", path="discover"
                    )
                )
            if discover.can_approve and not discover.approval.approved:
                found.append(DecisionOut(text="Approve the Process Map baseline", path="discover"))
        if roles is not None:
            waiting = [c for c in roles.conflicts if c.interpretation is None]
            if waiting:
                noun = "role conflict needs" if len(waiting) == 1 else "role conflicts need"
                found.append(
                    DecisionOut(
                        text=f"{len(waiting)} {noun} a proposed reading",
                        path="discover?tab=roles",
                    )
                )
            if roles.conflicts_note is not None and not roles.reference:
                not_evaluated.append(ROLES_NOT_EVALUATED)
        if design is not None:
            open_must = design.counts.must_have_open
            if open_must:
                noun = (
                    "Must-Have requirement has"
                    if len(open_must) == 1
                    else "Must-Have requirements have"
                )
                found.append(
                    DecisionOut(
                        text=f"{len(open_must)} {noun} no disposition",
                        path="design?tab=fitgap",
                    )
                )
            if design.gate.can_confirm and not design.phase.approved:
                found.append(DecisionOut(text="Confirm the fit-gap", path="design?tab=fitgap"))
        return found, not_evaluated

    def overview(self, initiative_id: str) -> OverviewState:
        record = self._repository.get_initiative(initiative_id)
        entry: HomeEntry = self._initiatives.known_entry(initiative_id)
        facts = read_facts(self._repository, record)
        failed: list[str] = []
        discover = self._discover_state(record, facts, failed)
        design = self._design_state(record, facts, failed)
        roles = self._roles_state(record, facts, failed)
        decisions, not_evaluated = self._decisions(facts, discover, design, roles)
        not_evaluated.extend(
            f"{name} could not be read, so its decisions were not checked." for name in failed
        )
        steps = (
            sum(1 for s in discover.findings.steps if s.review != "rejected")
            if discover is not None and discover.findings is not None
            else None
        )
        listing = _safe(lambda: self._runs.list_runs(record.id))
        recent = activity.collect(
            self._repository, record.id, listing.runs if listing is not None else ()
        )[:RECENT]
        return OverviewState(
            initiative_id=record.id,
            name=record.name,
            badge="reference" if record.reference else "synthetic" if record.synthetic else None,
            live=has_live_content(self._repository, record.id),
            next_action=overview.next_action(entry),
            pipeline=overview.pipeline(entry, facts),
            counts=overview.counts(entry, facts, steps),
            decisions=decisions,
            not_evaluated=not_evaluated,
            activity=recent,
        )

    # --- Decide and Deliver -------------------------------------------------------------------

    def decide(self, initiative_id: str) -> DecideState:
        record = self._repository.get_initiative(initiative_id)
        entry = self._initiatives.known_entry(initiative_id)
        facts = read_facts(self._repository, record)
        return previews.decide(
            record.id,
            record.name,
            _badge(record),
            facts,
            live=has_live_content(self._repository, record.id),
            open_items=overview.open_items_text(entry.open_items),
        )

    def deliver(self, initiative_id: str) -> DeliverState:
        record = self._repository.get_initiative(initiative_id)
        facts = read_facts(self._repository, record)
        design = self._design_state(record, facts)
        lines = design.lines if design is not None else []
        return previews.deliver(
            record.id,
            record.name,
            _badge(record),
            lines,
            live=has_live_content(self._repository, record.id),
        )
