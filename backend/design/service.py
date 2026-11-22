"""The service of Design and validate (M7a; spec 06). Routes are thin and call this.

A read changes nothing. A change takes the initiative's one lock, is refused while a run is going
and while the confirmed version is frozen, and keeps what it replaced in the unit's history.

M7a is Deterministic: no model runs here. Every output below is computed by code from stored
records: the counts, the lines, the gate, the stale marks, the sample selection. The fit-gap with no
target document is also Deterministic (M7 amendment C): every line reads Not Evidenced and adds a
question, with no model call. The model stages (reading the target documents, writing the
requirement text, classifying, suggesting targets) are added in M7b (`design.fitgap`,
`design.suggest`).
"""

from collections.abc import Callable, Sequence
from typing import Final

from ai.runs import RunService
from ai.runs.models import RunRecord
from app.actor import LOCAL_ACTOR
from design import confirm, lines, read
from design.documents import TargetSet, load_target_set
from design.models import (
    KIND_QUESTION,
    NOT_RECORDED,
    PIPELINE_FITGAP,
    PIPELINE_SUGGEST,
    Deployment,
    DesignCounts,
    DesignState,
    DesignTargetFile,
    Generated,
    Sample,
    TargetChange,
    TargetProfile,
    target_label,
)
from design.schemas import (
    CoverageRefOut,
    DesignStateOut,
    GateOut,
    LineDetails,
    LineEditBody,
    LineOut,
    PhaseOut,
    ProfileOut,
    StaleOut,
    StepRefOut,
    SuggestionsOut,
    TargetBody,
    UnitRefOut,
)
from design.store import DesignStore
from design.target_ingest import TargetIngest
from discover import approve, source_roles
from discover.edit_errors import EditConflict, EditRefused
from discover.errors import DiscoverError
from discover.locks import initiative_lock
from discover.stores import KIND_EVIDENCE, KIND_STEP, DiscoverStore
from frame.models import CapabilityNode
from frame.store import MapStore
from repository.clock import Clock, utc_now
from repository.errors import RecordNotFound
from repository.interface import Repository
from repository.models import InitiativeRecord, Unit

KIND_RULE: Final = "rule"
RUN_GOING: Final = "A run is going on this initiative. Nothing was changed."


class NoSuchLine(DiscoverError):
    def __init__(self, what: str) -> None:
        super().__init__(f"There is no such {what} in this initiative. Nothing was changed.")


def _path(node: CapabilityNode, by_id: dict[str, CapabilityNode]) -> str:
    names = [node.name]
    seen = {node.id}
    parent = node.parent_id
    while parent is not None and parent in by_id and parent not in seen:
        seen.add(parent)
        names.append(by_id[parent].name)
        parent = by_id[parent].parent_id
    return " > ".join(reversed(names))


class DesignService:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        *,
        clock: Clock = utc_now,
        run_starter: Callable[[str, str | None], RunRecord] | None = None,
        suggest_starter: Callable[[str], RunRecord] | None = None,
        suggestions_reader: Callable[[str], SuggestionsOut | None] | None = None,
        model_refusal: Callable[[str], str | None] | None = None,
        refine_enabled: bool = False,
    ) -> None:
        self._repository = repository
        self._runs = runs
        self._clock = clock
        self._store = DesignStore(repository)
        self._discover = DiscoverStore(repository, clock=clock)
        self._maps = MapStore(repository)
        self._ingest = TargetIngest(repository, clock=clock)
        self._run_starter = run_starter
        self._suggest_starter = suggest_starter
        self._suggestions = suggestions_reader
        self._model_refusal = model_refusal
        self._refine_enabled = refine_enabled

    # --- facts --------------------------------------------------------------------------------

    def _record(self, initiative_id: str) -> InitiativeRecord:
        return self._repository.get_initiative(initiative_id)

    def _discover_version(self, initiative_id: str) -> str | None:
        """The Discover version this fit-gap rests on: the open draft, else the latest approved,
        else
        None ("Not recorded")."""
        versions = self._discover.read_versions(initiative_id)
        return versions.draft or approve.latest_approved(versions)

    def ensure_editable(self, initiative_id: str) -> None:
        """Raise EditConflict while a run is going or the confirmed version is frozen."""
        if self._runs.has_active_run(initiative_id):
            raise EditConflict(RUN_GOING)
        versions = self._store.read_versions(initiative_id)
        if confirm.is_frozen(versions):
            raise EditConflict(confirm.frozen_sentence(versions))

    def _stale(
        self, initiative_id: str, state: DesignState, profile: TargetProfile | None
    ) -> StaleOut:
        reasons: list[str] = []
        generated = state.generated
        if generated is not None:
            current = self._discover_version(initiative_id)
            if (
                generated.discover_version is not None
                and current is not None
                and current != generated.discover_version
            ):
                reasons.append(
                    f"Discover is now at version {current}; the fit-gap was made on version "
                    f"{generated.discover_version}."
                )
            if profile is not None and state.target_signature not in (None, target_label(profile)):
                reasons.append(
                    f"The target was changed to {target_label(profile)} after the fit-gap was made "
                    f"for {state.target_signature}."
                )
        return StaleOut(stale=bool(reasons), reasons=reasons)

    @staticmethod
    def _profile_out(profile: TargetProfile | None) -> ProfileOut | None:
        if profile is None:
            return None
        return ProfileOut(
            vendor=profile.vendor,
            product=profile.product,
            edition=profile.edition,
            version=profile.version,
            deployment=profile.deployment,
            stands=profile.stands,
            chosen_from=profile.chosen_from,
            category=profile.category,
            label=target_label(profile),
        )

    def _phase(self, initiative_id: str, mode_reference: bool) -> PhaseOut:
        file = self._store.read_versions(initiative_id)
        record = next(
            (r for r in file.versions if r.version == confirm.latest_confirmed(file)), None
        )
        frozen = confirm.is_frozen(file)
        return PhaseOut(
            chip=confirm.chip_text(file) or "In Progress",
            approved=confirm.is_confirmed(file),
            frozen=frozen,
            version=confirm.current_label(file),
            draft=file.draft,
            record=record,
            frozen_sentence=confirm.frozen_sentence(file) if frozen else None,
            footer=confirm.footer_text(file),
        )

    def _latest_run(self, initiative_id: str, state: DesignState) -> RunRecord | None:
        for run_id in reversed(state.run_ids):
            try:
                return self._runs.get(initiative_id, run_id)
            except RecordNotFound:
                continue
        return None

    # --- the screen ---------------------------------------------------------------------------

    def state(self, initiative_id: str) -> DesignStateOut:
        record = self._record(initiative_id)
        target_file = self._store.read_target(initiative_id)
        state = self._store.read_state(initiative_id)
        requirements = self._store.requirements(initiative_id)
        target = load_target_set(self._repository, record)
        counts = read.counts(requirements)
        phase = self._phase(initiative_id, record.reference)
        generated = state.generated
        run = self._latest_run(initiative_id, state)
        run_active = self._runs.has_active_run(initiative_id)
        cannot = self._cannot_run(initiative_id, record, target_file, counts.requirements, target)
        suggest_refusal = self._cannot_suggest(initiative_id, record, run_active)
        blocker = confirm.blocker(
            confirm.Facts(
                requirements=counts.requirements,
                target_chosen=target_file.profile is not None,
                made=generated is not None,
                run_active=run_active,
                must_have_open=counts.must_have_open,
            )
        )
        file = self._store.read_versions(initiative_id)
        suggestions = self._suggestions(initiative_id) if self._suggestions else None
        return DesignStateOut(
            initiative_id=initiative_id,
            name=record.name,
            reference=record.reference,
            badge="reference" if record.reference else None,
            target=self._profile_out(target_file.profile),
            suggestions=suggestions,
            documents=target.documents,
            reading=target.reading,
            lines=read.all_lines(requirements, target),
            counts=counts,
            phase=phase,
            stale=self._stale(initiative_id, state, target_file.profile),
            gate=GateOut(
                can_confirm=blocker is None and not confirm.is_frozen(file),
                blocker=confirm.ALREADY_CONFIRMED if confirm.is_frozen(file) else blocker,
                must_have_open=counts.must_have_open,
            ),
            generated=generated,
            generated_line=(
                None
                if generated is None
                else f"Generated {generated.at[:10]}, "
                + (f"run {generated.run_id}" if generated.run_id else "no model run")
            ),
            run=run,
            run_kind=(
                None
                if run is None
                else "suggest"
                if run.pipeline == PIPELINE_SUGGEST
                else "fitgap"
                if run.pipeline == PIPELINE_FITGAP
                else None
            ),
            timings=state.timings.get(run.run_id, []) if run is not None else [],
            sample=read.sample_out(state),
            search_partial=generated is not None and generated.search_coverage == "partial",
            cannot_run_reason=cannot,
            can_retry=(
                cannot is None
                and run is not None
                and run.pipeline == PIPELINE_FITGAP
                and run.status in {"failed", "cancelled", "partial"}
            ),
            cannot_suggest_reason=suggest_refusal,
            run_needs_model=bool(target.units) or bool(self._ingest.list_sources(initiative_id)),
            refine_enabled=self._refine_enabled,
            can_open_next_version=confirm.is_frozen(file),
        )

    def _cannot_run(
        self,
        initiative_id: str,
        record: InitiativeRecord,
        target_file: DesignTargetFile,
        requirements: int,
        target: TargetSet,
    ) -> str | None:
        if self._runs.has_active_run(initiative_id):
            return RUN_GOING
        versions = self._store.read_versions(initiative_id)
        if confirm.is_frozen(versions):
            return confirm.frozen_sentence(versions)
        if target_file.profile is None:
            return "Choose a target solution first. Nothing was started."
        if requirements == 0:
            return (
                "There is no requirement yet. Send rules to requirements on the Roles and RACI "
                "tab of Discover first. Nothing was started."
            )
        if target.documents and self._model_refusal is not None:
            return self._model_refusal(initiative_id)
        if target.documents and self._run_starter is None:
            return "Running the fit-gap against target documents is not available in this build."
        return None

    def _cannot_suggest(
        self, initiative_id: str, record: InitiativeRecord, run_active: bool
    ) -> str | None:
        if run_active:
            return RUN_GOING
        versions = self._store.read_versions(initiative_id)
        if confirm.is_frozen(versions):
            return confirm.frozen_sentence(versions)
        if self._suggest_starter is None:
            return "Suggesting options is not available in this build."
        if self._model_refusal is not None:
            return self._model_refusal(initiative_id)
        return None

    # --- the target ---------------------------------------------------------------------------

    def set_target(self, initiative_id: str, body: TargetBody) -> DesignStateOut:
        """Save the Target Solution Profile from the form (DSV-02, DSV-04)."""
        with initiative_lock(initiative_id):
            self.ensure_editable(initiative_id)
            self._record(initiative_id)
            vendor, product = body.vendor.strip(), body.product.strip()
            if not vendor or not product:
                raise EditRefused("Vendor and Product are required. Nothing was changed.")
            profile = TargetProfile(
                vendor=vendor,
                product=product,
                edition=(body.edition or "").strip() or None,
                version=(body.version or "").strip() or None,
                deployment=body.deployment,
                stands=body.stands,
                chosen_from="entered",
                chosen_at=self._clock(),
                chosen_by=LOCAL_ACTOR,
            )
            self._save_profile(initiative_id, profile)
        return self.state(initiative_id)

    def _save_profile(self, initiative_id: str, profile: TargetProfile) -> None:
        current = self._store.read_target(initiative_id)
        before = None if current.profile is None else target_label(current.profile)
        changes = list(current.changes)
        if before != target_label(profile):
            changes.append(
                TargetChange(
                    at=profile.chosen_at,
                    actor=LOCAL_ACTOR,
                    before=before,
                    after=target_label(profile),
                )
            )
        self._store.write_target(initiative_id, DesignTargetFile(profile=profile, changes=changes))

    def save_suggested_target(
        self, initiative_id: str, *, vendor: str, product: str, deployment: str, category: str
    ) -> DesignStateOut:
        """Save a product the person picked from the suggestions (DSV-03, DSV-04)."""
        with initiative_lock(initiative_id):
            self.ensure_editable(initiative_id)
            profile = TargetProfile(
                vendor=vendor,
                product=product,
                deployment=_deployment(deployment),
                stands=None,
                chosen_from="suggestion",
                category=category,
                chosen_at=self._clock(),
                chosen_by=LOCAL_ACTOR,
            )
            self._save_profile(initiative_id, profile)
        return self.state(initiative_id)

    def pick_suggestion(self, initiative_id: str, pick_id: str) -> DesignStateOut:
        """Choose one of the suggested products to run the fit-gap against (DSV-03). A category with
        no confident product has no vendor and product and cannot be chosen (DSV-02)."""
        found = self._suggestions(initiative_id) if self._suggestions else None
        if found is None:
            raise EditRefused("There are no suggestions to choose from. Nothing was changed.")
        for index, category in enumerate(found.categories):
            for product in category.products:
                if product.pick_id != pick_id:
                    continue
                if not product.vendor or not product.product:
                    raise EditRefused(
                        "This suggestion names a kind of solution, not a product, so it cannot be "
                        "the target. Choose Yes, I Have One and describe the product. "
                        "Nothing was changed."
                    )
                return self.save_suggested_target(
                    initiative_id,
                    vendor=product.vendor,
                    product=product.product,
                    deployment=product.deployment,
                    category=found.categories[index].category,
                )
        raise NoSuchLine("suggestion")

    # --- the target documents -----------------------------------------------------------------

    def add_document(self, initiative_id: str, file_name: str, data: bytes | bytearray) -> None:
        """Add one PDF as a target document (DSV-05). It never counts as as-is evidence."""
        self.ensure_editable(initiative_id)
        self._ingest.add(initiative_id, file_name, data)

    # --- lines --------------------------------------------------------------------------------

    def _requirement(self, initiative_id: str, req_id: str) -> Unit:
        for unit in lines.live(self._store.requirements(initiative_id)):
            if unit.id == req_id:
                return unit
        raise NoSuchLine("requirement")

    def line(self, initiative_id: str, req_id: str) -> LineOut:
        record = self._record(initiative_id)
        target = load_target_set(self._repository, record)
        return read.line_out(self._requirement(initiative_id, req_id), target.by_id)

    def line_details(self, initiative_id: str, req_id: str) -> LineDetails:
        record = self._record(initiative_id)
        target = load_target_set(self._repository, record)
        unit = self._requirement(initiative_id, req_id)
        rule = next(
            (
                r
                for r in self._repository.list_units(initiative_id, KIND_RULE)
                if r.id in lines.rule_ids(unit)
            ),
            None,
        )
        cited = lines.strings_of((rule.model_extra or {}).get("unit_ids")) if rule else []
        sits, steps = self._sits(initiative_id, record, set(cited))
        says = [rule.excerpt] if rule is not None and rule.excerpt.strip() else []
        return LineDetails(
            line=read.line_out(unit, target.by_id),
            where_it_sits=sits,
            steps=steps,
            sources_say=says,
            as_is=lines.today_text(unit),
            history=read.history_items(unit.history),
            citable=[
                UnitRefOut(
                    unit_id=item.id,
                    source_id=item.source_id,
                    location=item.location,
                    quote=item.excerpt,
                )
                for item in target.units
            ],
        )

    def _as_is_ids(self, record: InitiativeRecord) -> frozenset[str]:
        from discover.ingest import DiscoverIngest

        if record.reference:
            return source_roles.as_is_source_ids(source_roles.REFERENCE_SOURCE_ROLES)
        roles = {s.id: s.role for s in DiscoverIngest(self._repository).list_sources(record.id)}
        return source_roles.as_is_source_ids(roles)

    def _sits(
        self, initiative_id: str, record: InitiativeRecord, unit_ids: set[str]
    ) -> tuple[list[CoverageRefOut], list[StepRefOut]]:
        from discover import coverage_read, live_views

        if not unit_ids:
            return [], []
        capability_map = self._maps.read_map(initiative_id)
        nodes = {node.id: node for node in capability_map.nodes} if capability_map else {}
        evidence = self._repository.list_units(initiative_id, KIND_EVIDENCE)
        as_is = self._as_is_ids(record)
        counted = coverage_read.counted_units(evidence, as_is)
        by_l3: dict[str, list[Unit]] = {}
        for unit in counted:
            placed = live_views.placement(live_views.extra_of(unit))
            if placed is not None and placed.l3_id is not None:
                by_l3.setdefault(placed.l3_id, []).append(unit)
        sits: list[CoverageRefOut] = []
        seen: set[str] = set()
        for unit in evidence:
            if unit.id not in unit_ids:
                continue
            placed = live_views.placement(live_views.extra_of(unit))
            l3 = placed.l3_id if placed else None
            if l3 is None or l3 in seen or l3 not in nodes:
                continue
            seen.add(l3)
            sits.append(
                CoverageRefOut(
                    capability_id=l3,
                    path=_path(nodes[l3], nodes),
                    status=coverage_read.status_of(by_l3.get(l3, [])),
                )
            )
        steps = [
            StepRefOut(id=step.id, label=step.label)
            for step in self._repository.list_units(initiative_id, KIND_STEP)
            if step.verification != "rejected"
            and step.review != "rejected"
            and unit_ids & set(lines.strings_of(live_views.extra_of(step).get("unit_ids")))
        ]
        return sits, steps

    def _questions(self, initiative_id: str) -> list[Unit]:
        return self._store.questions(initiative_id)

    def edit_line(self, initiative_id: str, req_id: str, body: LineEditBody) -> LineDetails:
        """Change a requirement or its fit-gap line, with a reason (DSV-14)."""
        with initiative_lock(initiative_id):
            self.ensure_editable(initiative_id)
            record = self._record(initiative_id)
            target = load_target_set(self._repository, record)
            unit = self._requirement(initiative_id, req_id)
            changed, needs_question = lines.edit_line(
                unit,
                lines.LineEdit(
                    reason=body.reason,
                    disposition=body.disposition,
                    gap_type=body.gap_type,
                    must_have=body.must_have,
                    description=body.description,
                    cite_unit_ids=body.cite_unit_ids,
                    trigger_words=body.trigger_words,
                ),
                {item.id: item.excerpt for item in target.units},
                clock=self._clock,
            )
            if needs_question:
                changed = lines.with_fit_gap(
                    changed,
                    {**lines.fit_gap(changed), "question_to_ask": lines.default_question(changed)},
                )
            self._replace_requirement(initiative_id, changed)
            self._sync_question(initiative_id, changed)
        return self.line_details(initiative_id, req_id)

    def delete_requirement(self, initiative_id: str, req_id: str, reason: str) -> None:
        """Remove a requirement and its line (DSV-15)."""
        with initiative_lock(initiative_id):
            self.ensure_editable(initiative_id)
            unit = self._requirement(initiative_id, req_id)
            self._replace_requirement(
                initiative_id, lines.delete_requirement(unit, reason, clock=self._clock)
            )
            kept = [q for q in self._questions(initiative_id) if _question_req(q) != req_id]
            self._store.replace_questions(initiative_id, kept)

    def _replace_requirement(self, initiative_id: str, changed: Unit) -> None:
        stored = self._store.requirements(initiative_id)
        self._store.replace_requirements(
            initiative_id, [changed if unit.id == changed.id else unit for unit in stored]
        )

    # --- the question a Not Evidenced line adds -----------------------------------------------

    def _sync_question(self, initiative_id: str, unit: Unit) -> None:
        """A Not Evidenced line has one question in the log; a line that is no longer Not Evidenced
        has none that a model or the product made (a person's own stays: none are made by hand)."""
        questions = self._questions(initiative_id)
        mine = [q for q in questions if _question_req(q) == unit.id]
        if lines.disposition_of(unit) == "Not Evidenced":
            text = lines.fit_gap_text(unit, "question_to_ask") or lines.default_question(unit)
            if mine:
                return
            self._store.replace_questions(
                initiative_id,
                [*questions, make_question(questions, unit, text, self._clock(), "edit")],
            )
        elif mine:
            self._store.replace_questions(
                initiative_id, [q for q in questions if _question_req(q) != unit.id]
            )

    # --- the fit-gap with no target document (Deterministic, amendment C) ---------------------

    def make_deterministic(self, initiative_id: str) -> None:
        """No target document: every line without a person's edit reads Not Evidenced and adds a
        question. No model is called and no run record exists; the state says so."""
        with initiative_lock(initiative_id):
            self.ensure_editable(initiative_id)
            now = self._clock()
            profile = self._store.read_target(initiative_id).profile
            requirements = self._store.requirements(initiative_id)
            questions = self._questions(initiative_id)
            changed: dict[str, Unit] = {}
            for unit in lines.live(requirements):
                if lines.extra(unit).get("edited") is True and lines.disposition_of(unit):
                    continue
                gap = lines.line_record(
                    disposition="Not Evidenced",
                    gap_type="None",
                    gap_reason="No target document was added, so there was nothing to search.",
                    target_unit_ids=[],
                    trigger_words=[],
                    reading=None,
                    local_change=None,
                    question_to_ask=lines.default_question(unit),
                    search_partial=False,
                    basis="Inferred",
                    confidence="High",
                    provenance="Automated",
                    verification="verified",
                    run_id=None,
                    at=now,
                )
                updated = lines.with_fit_gap(unit, gap)
                changed[unit.id] = updated
                if not any(_question_req(q) == unit.id for q in questions):
                    questions = [
                        *questions,
                        make_question(
                            questions, updated, lines.default_question(unit), now, "deterministic"
                        ),
                    ]
            self._store.replace_requirements(
                initiative_id, [changed.get(unit.id, unit) for unit in requirements]
            )
            self._store.replace_questions(initiative_id, questions)
            self.record_generation(
                initiative_id,
                Generated(
                    at=now,
                    mode="deterministic",
                    run_id=None,
                    discover_version=self._discover_version(initiative_id),
                    target_label=None if profile is None else target_label(profile),
                    search_coverage=None,
                    documents=0,
                ),
                checks=[
                    "No model run: every line is Not Evidenced because no target document was added"
                ],
                completed=["classifying"],
            )

    def record_generation(
        self,
        initiative_id: str,
        generated: Generated,
        *,
        checks: Sequence[str],
        completed: Sequence[str],
    ) -> None:
        """Record how the lines were made, pick the sample, and remember the target they were made
        for. Called after a run's last stage and after the deterministic path."""
        requirements = self._store.requirements(initiative_id)
        chosen = read.sample_lines(requirements)

        def change(state: DesignState) -> DesignState:
            return state.model_copy(
                update={
                    "generated": generated,
                    "target_signature": generated.target_label,
                    "checks_run": list(checks),
                    "completed": list(completed),
                    "sample": Sample(
                        line_ids=chosen, selected_at=generated.at, rule=read.SAMPLE_RULE
                    ),
                }
            )

        self._store.update_state(initiative_id, change)

    # --- running ------------------------------------------------------------------------------

    def run_fitgap(self, initiative_id: str, from_stage: str | None) -> DesignStateOut:
        """Run the Fit-Gap. With no target document it is the deterministic path (no model call)."""
        record = self._record(initiative_id)
        target_file = self._store.read_target(initiative_id)
        requirements = lines.live(self._store.requirements(initiative_id))
        target = load_target_set(self._repository, record)
        reason = self._cannot_run(initiative_id, record, target_file, len(requirements), target)
        if reason is not None:
            raise EditConflict(reason)
        if not target.documents:
            self.make_deterministic(initiative_id)
            return self.state(initiative_id)
        if self._run_starter is None:
            raise EditConflict("Running the fit-gap against target documents is not available.")
        self._run_starter(initiative_id, from_stage)
        return self.state(initiative_id)

    def start_suggest(self, initiative_id: str) -> DesignStateOut:
        if self._suggest_starter is None:
            raise EditConflict("Suggesting options is not available in this build.")
        reason = self._cannot_suggest(initiative_id, self._record(initiative_id), False)
        if reason is not None:
            raise EditConflict(reason)
        self._suggest_starter(initiative_id)
        return self.state(initiative_id)

    # --- the gate -----------------------------------------------------------------------------

    def confirm(self, initiative_id: str) -> DesignStateOut:
        """Confirm the fit-gap: freeze a version with a version record (DSV-19)."""
        with initiative_lock(initiative_id):
            record = self._record(initiative_id)
            file = self._store.read_versions(initiative_id)
            target_file = self._store.read_target(initiative_id)
            state = self._store.read_state(initiative_id)
            requirements = self._store.requirements(initiative_id)
            counts = read.counts(requirements)
            confirm.check_gate(
                file,
                confirm.Facts(
                    requirements=counts.requirements,
                    target_chosen=target_file.profile is not None,
                    made=state.generated is not None,
                    run_active=self._runs.has_active_run(initiative_id),
                    must_have_open=counts.must_have_open,
                ),
            )
            assert target_file.profile is not None  # the gate checked it
            now = self._clock()
            version = confirm.build_record(
                file,
                at=now,
                mode="reference" if record.reference else "live",
                discover_version=self._discover_version(initiative_id),
                target=target_label(target_file.profile),
                counts=DesignCounts(
                    requirements=counts.requirements,
                    with_disposition=counts.with_disposition,
                    standard_fit=counts.standard_fit,
                    configurable=counts.configurable,
                    local_process_change=counts.local_process_change,
                    unsupported=counts.unsupported,
                    not_evidenced=counts.not_evidenced,
                    must_have_proposed=counts.must_have_proposed,
                ),
                generated=state.generated,
                checks_run=state.checks_run,
            )
            self._store.write_versions(initiative_id, confirm.confirmed_file(file, version))
        return self.state(initiative_id)

    def open_next_version(self, initiative_id: str) -> DesignStateOut:
        with initiative_lock(initiative_id):
            file = self._store.read_versions(initiative_id)
            confirm.check_can_open(file)
            self._store.write_versions(initiative_id, confirm.opened_file(file))
        return self.state(initiative_id)


def _deployment(value: str) -> Deployment:
    """A suggestion's deployment as the form's: Varies and Not known are "Not Decided"."""
    if value == "Cloud":
        return "Cloud"
    if value == "On-Premises":
        return "On-Premises"
    if value == "Hybrid":
        return "Hybrid"
    return "Not Decided"


def _question_req(question: Unit) -> str | None:
    value = (question.model_extra or {}).get("req_id")
    return value if isinstance(value, str) else None


def make_question(
    existing: Sequence[Unit], requirement: Unit, text: str, at: str, how: str
) -> Unit:
    """The question a Not Evidenced line adds to the log (DSV-10, DSV-22): its own unit kind,
    because
    the Gaps tab's clarification list is Discover's and is left as it is (M7 decision)."""
    from discover.findings_edits import next_id

    number = next_id("FQ", existing)
    return Unit.from_json(
        {
            "id": number,
            "kind": KIND_QUESTION,
            "label": " ".join(text.split()),
            "source_id": requirement.source_id or NOT_RECORDED,
            "location": requirement.location or NOT_RECORDED,
            "excerpt": "",
            "basis": "Inferred",
            "confidence": "High",
            "provenance": "Automated",
            "verification": "verified",
            "review": "not_reviewed",
            "phase": "design",
            "version": 1,
            "links": [{"kind": "requirement", "id": requirement.id}],
            "flags": [],
            "created_by": f"design:{how}",
            "origin": "live",
            "reviewed_by": None,
            "reviewed_at": None,
            "history": [],
            "namespace": "F",
            "req_id": requirement.id,
            "fg_id": lines.fg_id(requirement.id),
            "added_at": at,
        }
    )


__all__ = ["DesignService", "NoSuchLine", "make_question"]
