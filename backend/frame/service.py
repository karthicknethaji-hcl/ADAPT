"""The Frame service: everything the Frame screen does (spec 04 FRM-01 to FRM-21; M4 plan).

It composes the form rules, the P-04 run, the workbook import, the tree changes, the baseline and
versions, and the downloads. Routes are thin and call this; storage goes through the repository.

Rules worth knowing (each is tested):
- A map that fails the structure check is never stored or shown (DR-3). Every change and Apply is
  checked the same way, so a map in storage always passes.
- A confirmed map is frozen. A change needs a new version first (FRM-18, FRM-19), and making one
  lists what depends on the map. Until Discover exists, what depends on it is the evidence units
  placed on it; nothing is written to those units (REF-09), so they are listed and not flagged.
- The reference initiative's loaded nodes are never changed. The first change or the confirm copies
  them into this initiative's own map record (copy on write).
- Every change is logged with a reason and keeps the original in `before` (FRM-17).
"""

import hashlib
import re
import threading
from collections.abc import Callable, Mapping, Sequence
from typing import Final, Literal

from ai.runs import RunRecord, RunService
from ai.verifiers.findings import REJECT
from frame import tree
from frame.errors import (
    ImportRefused,
    MapExists,
    MapFrozen,
    MapNotFrozen,
    NoSuchMap,
    NothingToConfirm,
    ReasonRefused,
    ReasonRequired,
    StructureRefused,
)
from frame.inputs import validate_form
from frame.models import (
    CapabilityMap,
    CapabilityNode,
    ChangeAction,
    FormMode,
    FrameData,
    FrameInputs,
    ImportInfo,
    MapChange,
    NodeSource,
    VersionRecord,
    to_level,
)
from frame.pipeline import PIPELINE_ID, ReviewBounds, build_generate_pipeline
from frame.schemas import FrameState, ImportCheck, MapView, VersionSummary
from frame.store import MapStore
from frame.workbook import (
    ExportAbout,
    ExportNode,
    ImportedNode,
    ImportResult,
    build_export,
    build_template,
    read_model,
)
from repository.clock import Clock, utc_now
from repository.errors import RecordNotFound
from repository.interface import Repository
from repository.models import InitiativeRecord

MAX_REASON_CHARS: Final = 300
MODEL_SOURCE_ID: Final = "MODEL-1"
ACTOR: Final = "local"
EXPORT_CONFIDENTIAL_NOTE: Final = "BASF-confidential working data; not hosted"


def _is_placed(extra: Mapping[str, object]) -> bool:
    """A unit sits on a level 3 capability of the map: its stored placement names one (M2 stored
    kinds, K1: `placement.l3_id`)."""
    placement = extra.get("placement")
    return isinstance(placement, dict) and bool(placement.get("l3_id"))


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def counts_summary(counts: dict[int, int]) -> str:
    """ "1 top level, 5 groups, 15 capabilities, 33 sub-capabilities" (the prototype's line)."""
    return ", ".join(
        (
            f"{counts.get(1, 0)} top level"
            if counts.get(1, 0) == 1
            else f"{counts.get(1, 0)} top levels",
            _plural(counts.get(2, 0), "group", "groups"),
            _plural(counts.get(3, 0), "capability", "capabilities"),
            _plural(counts.get(4, 0), "sub-capability", "sub-capabilities"),
        )
    )


def _next_version(versions: Sequence[VersionRecord]) -> str:
    highest = 0
    for record in versions:
        parts = record.version.split(".")
        if len(parts) == 2 and parts[1].isdecimal():
            highest = max(highest, int(parts[1]))
    return f"0.{highest + 1}"


def _clean_reason(reason: str) -> str:
    cleaned = " ".join(reason.split())
    if not cleaned:
        raise ReasonRequired
    if len(cleaned) > MAX_REASON_CHARS:
        raise ReasonRefused(MAX_REASON_CHARS)
    return cleaned


def _slug(text: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return (slug or "initiative")[:40]


class FrameService:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        *,
        review_bounds: Callable[[], ReviewBounds | None] = lambda: None,
        clock: Clock = utc_now,
    ) -> None:
        self._repository = repository
        self._runs = runs
        self._store = MapStore(repository)
        self._bounds = review_bounds
        self._clock = clock
        self._lock = threading.RLock()

    # --- creating and generating --------------------------------------------------------------

    def create_initiative(
        self, mode: FormMode, name: str, industry: str, inputs: FrameInputs
    ) -> InitiativeRecord:
        """Create the initiative with what was entered (FRM-01 to FRM-05), so opening it again shows
        the form as it was left (HOM-09, H4). Raises FormRefused; nothing is created then."""
        clean_name, clean_industry, clean_inputs = validate_form(mode, name, industry, inputs)
        record = self._repository.create_initiative(clean_name)
        return self._repository.update_initiative(
            record.id, self._with_form(mode, clean_industry, clean_inputs, None)
        )

    @staticmethod
    def _with_form(
        mode: FormMode, industry: str, inputs: FrameInputs, import_info: ImportInfo | None
    ) -> Callable[[InitiativeRecord], InitiativeRecord]:
        data = FrameData(mode=mode, inputs=inputs, import_info=import_info)
        frame = data.model_dump(mode="json")

        def change(record: InitiativeRecord) -> InitiativeRecord:
            return record.model_copy(update={"industry": industry, "frame": frame})

        return change

    def start_generation(
        self, initiative_id: str, name: str, industry: str, inputs: FrameInputs
    ) -> RunRecord:
        """Save the form and start the P-04 run (FRM-09). Raises FormRefused, MapExists,
        RunRefused or RunConflict (nothing was saved or started)."""
        clean_name, clean_industry, clean_inputs = validate_form("generate", name, industry, inputs)
        with self._lock:
            if self._store.read_map(initiative_id) is not None:
                raise MapExists
            self._save_form(initiative_id, clean_name, "generate", clean_industry, clean_inputs)
            pipeline = build_generate_pipeline(
                store=self._store,
                initiative_id=initiative_id,
                name=clean_name,
                industry=clean_industry,
                inputs=clean_inputs,
                bounds=self._bounds(),
            )
            return self._runs.start(initiative_id, pipeline)

    def _save_form(
        self,
        initiative_id: str,
        name: str,
        mode: FormMode,
        industry: str,
        inputs: FrameInputs,
        import_info: ImportInfo | None = None,
    ) -> None:
        change = self._with_form(mode, industry, inputs, import_info)

        def rename_and_set(record: InitiativeRecord) -> InitiativeRecord:
            return change(record).model_copy(update={"name": name})

        self._repository.update_initiative(initiative_id, rename_and_set)

    # --- importing ----------------------------------------------------------------------------

    @staticmethod
    def check_import(data: bytes) -> tuple[ImportResult, ImportCheck]:
        """What a workbook holds, with nothing kept (FRM-07)."""
        result = read_model(data)
        counted = {str(level): count for level, count in result.counts.items()}
        declared = {str(level): count for level, count in result.declared.items()}
        summary = (
            counts_summary(result.counts) if result.counts and any(result.counts.values()) else None
        )
        return result, ImportCheck(
            ok=result.ok,
            summary=summary,
            counts=counted,
            declared=declared,
            not_imported=list(result.not_imported),
            warnings=list(result.warnings),
            problems=list(result.problems),
        )

    def import_model(
        self,
        initiative_id: str,
        name: str,
        industry: str,
        filename: str,
        data: bytes,
    ) -> CapabilityMap:
        """Keep a supplied model exactly as written (FRM-06 to FRM-08). The bytes are read again
        here, never trusted from an earlier check. Raises FormRefused, MapExists or ImportRefused;
        nothing is kept then."""
        clean_name, clean_industry, _ = validate_form("import", name, industry, FrameInputs())
        result = read_model(data)
        if not result.ok:
            raise ImportRefused(result.problems)
        with self._lock:
            if self._store.read_map(initiative_id) is not None:
                raise MapExists
            digest = hashlib.sha256(data).hexdigest()
            info = ImportInfo(source_id=MODEL_SOURCE_ID, file=filename[:200], sha256=digest)
            nodes = [self._supplied(node) for node in result.nodes]
            capability_map = CapabilityMap(
                version=None,
                state="draft",
                mode="imported",
                nodes=nodes,
                notes=[*result.warnings],
            )
            self._repository.write_upload(
                initiative_id, f"{MODEL_SOURCE_ID}_{_slug(filename)}.xlsx", data, subfolder="frame"
            )
            self._save_form(
                initiative_id, clean_name, "import", clean_industry, FrameInputs(), info
            )
            self._store.write_map(initiative_id, capability_map)
            self._store.append_changes(
                initiative_id,
                [
                    MapChange(
                        at=self._clock(),
                        actor=ACTOR,
                        action="import",
                        version=None,
                        node_ids=[],
                        reason="Supplied model imported as written.",
                        before=[],
                        after=[{"nodes": len(nodes)}],
                    )
                ],
            )
            return capability_map

    @staticmethod
    def _supplied(node: ImportedNode) -> CapabilityNode:
        level = to_level(node.level)
        assert level is not None  # the importer only returns levels 1 to 4
        return CapabilityNode(
            id=node.id,
            level=level,
            name=node.name,
            parent_id=node.parent_id,
            why=None,
            status="supplied",
            origin="supplied",
            basis="Stated",
            provenance="Manual",
            verification="verified",
            source=NodeSource(kind="file", ref=MODEL_SOURCE_ID, location=f"Model!{node.row}"),
        )

    @staticmethod
    def import_template() -> bytes:
        return build_template()

    # --- reading the state --------------------------------------------------------------------

    def state(self, initiative_id: str) -> FrameState:
        record = self._repository.get_initiative(initiative_id)
        capability_map = self._store.read_map(initiative_id)
        versions = self._store.read_versions(initiative_id)
        frame = FrameData.model_validate(record.frame) if record.frame else None
        run = None
        stage = "describe"
        if capability_map is not None:
            stage = "confirmed" if capability_map.state == "confirmed" else "review"
        else:
            run = self._latest_run(initiative_id)
            if run is not None and run.status in ("running", "cancelling"):
                stage = "generating"
            elif run is not None and run.status == "failed":
                stage = "failed"
            else:
                run = None
        view = self._view(initiative_id, capability_map, versions) if capability_map else None
        badge = (
            "reference"
            if record.reference
            else "live"
            if capability_map is not None and capability_map.mode == "generated"
            else None
        )
        return FrameState(
            stage=stage,
            mode=frame.mode if frame else None,
            name=record.name,
            industry=record.industry,
            inputs=frame.inputs if frame else None,
            import_file=frame.import_info.file if frame and frame.import_info else None,
            run=run,
            map=view,
            versions=[
                VersionSummary(
                    version=v.version, confirmed_at=v.confirmed_at, confirmed_by=v.confirmed_by
                )
                for v in versions
            ],
            stale=self._dependents(initiative_id) if capability_map is not None else [],
            reference=record.reference,
            badge=badge,
        )

    def _latest_run(self, initiative_id: str) -> RunRecord | None:
        runs = [r for r in self._runs.list_runs(initiative_id).runs if r.pipeline == PIPELINE_ID]
        return runs[-1] if runs else None

    def _view(
        self,
        initiative_id: str,
        capability_map: CapabilityMap,
        versions: Sequence[VersionRecord],
    ) -> MapView:
        changes = self._store.read_changes(initiative_id)
        since = 0
        for change in reversed(changes):
            if change.action in ("confirm", "new_version", "import"):
                break
            since += 1
        return MapView(
            version=capability_map.version,
            state=capability_map.state,
            mode=capability_map.mode,
            framework=capability_map.framework,
            run_id=capability_map.run_id,
            nodes=tree.tree_order(capability_map.nodes),
            counts={str(level): n for level, n in tree.level_counts(capability_map.nodes).items()},
            checks=capability_map.checks,
            notes=capability_map.notes,
            changes=since,
            from_baseline=capability_map.state == "draft" and bool(versions),
        )

    def _dependents(self, initiative_id: str) -> list[str]:
        """What depends on the map (FRM-19). Until Discover links steps (M5) this is the evidence
        units placed on the map. Nothing is written to them (REF-09): they are listed."""
        try:
            units = self._repository.list_units(initiative_id, "evidence_unit")
        except RecordNotFound:
            return []
        placed = sum(1 for unit in units if _is_placed(unit.model_extra or {}))
        return [f"{placed} evidence units placed on the map"] if placed else []

    # --- changing the map ---------------------------------------------------------------------

    def _working_map(self, initiative_id: str) -> CapabilityMap:
        capability_map = self._store.read_map(initiative_id)
        if capability_map is None:
            raise NoSuchMap
        if capability_map.state == "confirmed":
            raise MapFrozen(capability_map.version)
        return capability_map

    def _apply(
        self,
        initiative_id: str,
        action: ChangeAction,
        what: str,
        reason: str,
        change: Callable[[Sequence[CapabilityNode]], tuple[list[CapabilityNode], list[str]]],
    ) -> MapView:
        """Run a tree change on the draft map, check the structure of the result (DR-3), keep it and
        log it with its reason and the original nodes. Nothing is kept if any step refuses."""
        cleaned = _clean_reason(reason)
        with self._lock:
            capability_map = self._working_map(initiative_id)
            before_nodes = {node.id: node for node in capability_map.nodes}
            new_nodes, touched = change(capability_map.nodes)
            findings = [f for f in tree.structure_findings(new_nodes) if f.action == REJECT]
            if findings:
                raise StructureRefused(what, tree.describe_findings(findings))
            updated = capability_map.model_copy(update={"nodes": new_nodes})
            self._store.write_map(initiative_id, updated)
            after_nodes = {node.id: node for node in new_nodes}
            self._store.append_changes(
                initiative_id,
                [
                    MapChange(
                        at=self._clock(),
                        actor=ACTOR,
                        action=action,
                        version=capability_map.version,
                        node_ids=touched,
                        reason=cleaned,
                        before=[
                            before_nodes[i].model_dump(mode="json")
                            for i in touched
                            if i in before_nodes
                        ],
                        after=[
                            after_nodes[i].model_dump(mode="json")
                            for i in touched
                            if i in after_nodes
                        ],
                    )
                ],
            )
            return self._view(initiative_id, updated, self._store.read_versions(initiative_id))

    def edit_node(
        self, initiative_id: str, node_id: str, *, name: str | None, why: str | None, reason: str
    ) -> MapView:
        return self._apply(
            initiative_id,
            "edit",
            "This change",
            reason,
            lambda nodes: (tree.edit_node(nodes, node_id, name=name, why=why), [node_id]),
        )

    def add_node(self, initiative_id: str, parent_id: str, *, name: str, why: str) -> MapView:
        def change(nodes: Sequence[CapabilityNode]) -> tuple[list[CapabilityNode], list[str]]:
            new_nodes, node = tree.add_node(nodes, parent_id, name=name, why=why)
            return new_nodes, [node.id]

        return self._apply(initiative_id, "add", "This item", why, change)

    def move_node(
        self, initiative_id: str, node_id: str, parent_id: str, *, reason: str
    ) -> MapView:
        return self._apply(
            initiative_id,
            "move",
            "This move",
            reason,
            lambda nodes: (tree.move_node(nodes, node_id, parent_id), [node_id]),
        )

    def remove_node(self, initiative_id: str, node_id: str, *, reason: str) -> MapView:
        return self._apply(
            initiative_id,
            "remove",
            "This removal",
            reason,
            lambda nodes: tree.remove_node(nodes, node_id),
        )

    # --- baseline and versions ----------------------------------------------------------------

    def confirm_baseline(self, initiative_id: str) -> MapView:
        """Freeze the map as the next version and write its version record (FRM-18, spec 04 5.4)."""
        with self._lock:
            capability_map = self._store.read_map(initiative_id)
            if capability_map is None:
                raise NoSuchMap
            if capability_map.state == "confirmed":
                raise NothingToConfirm
            findings = [
                f for f in tree.structure_findings(capability_map.nodes) if f.action == REJECT
            ]
            if findings:
                raise StructureRefused("Confirming this map", tree.describe_findings(findings))
            versions = self._store.read_versions(initiative_id)
            label = capability_map.version or "0.1"
            at = self._clock()
            nodes = tree.confirmed(capability_map.nodes)
            frozen = capability_map.model_copy(
                update={"version": label, "state": "confirmed", "nodes": nodes}
            )
            changes = self._store.read_changes(initiative_id)
            record = VersionRecord(
                version=label,
                date=at[:10],
                counts={str(level): n for level, n in tree.level_counts(nodes).items()},
                sources_used=self._sources_used(initiative_id, capability_map),
                mode=capability_map.mode,
                rules_applied=[
                    "Four levels, one root",
                    "Every node has a parent exactly one level above",
                    "Unique ids",
                    "No repeated name under one parent (generated and added items)",
                    "Every generated or added item says why it is here",
                ],
                checks_run=[
                    "structure_four_levels: passed",
                    *[
                        f"{name}: passed"
                        for name in (capability_map.checks.run if capability_map.checks else [])
                    ],
                ],
                changes_since_generation=sum(
                    1 for c in changes if c.action not in ("confirm", "new_version", "import")
                ),
                confirmed_by=ACTOR,
                confirmed_at=at,
                input_change_impact=[] if not versions else self._dependents(initiative_id),
                nodes=nodes,
            )
            self._store.write_map(initiative_id, frozen)
            self._store.append_version(initiative_id, record)
            self._store.append_changes(
                initiative_id,
                [
                    MapChange(
                        at=at,
                        actor=ACTOR,
                        action="confirm",
                        version=label,
                        node_ids=[],
                        reason=f"Baseline version {label} confirmed.",
                        before=[],
                        after=[{"version": label}],
                    )
                ],
            )
            return self._view(initiative_id, frozen, [*versions, record])

    def _sources_used(self, initiative_id: str, capability_map: CapabilityMap) -> list[str]:
        if capability_map.mode == "imported":
            record = self._repository.get_initiative(initiative_id)
            frame = FrameData.model_validate(record.frame) if record.frame else None
            info = frame.import_info if frame else None
            return [f"Supplied model {info.source_id} ({info.file})"] if info else ["Not recorded"]
        if capability_map.mode == "reference":
            return ["Reference data"]
        return ["The Frame form inputs", f"Run {capability_map.run_id or 'Not recorded'}"]

    def new_version(self, initiative_id: str) -> MapView:
        """Open the next version of a frozen map for change (FRM-19) and list what depends on the
        map, which is marked stale. Raises MapNotFrozen if the map is not frozen."""
        with self._lock:
            capability_map = self._store.read_map(initiative_id)
            if capability_map is None:
                raise NoSuchMap
            if capability_map.state != "confirmed":
                raise MapNotFrozen
            versions = self._store.read_versions(initiative_id)
            label = _next_version(versions)
            draft = capability_map.model_copy(update={"version": label, "state": "draft"})
            self._store.write_map(initiative_id, draft)
            impact = self._dependents(initiative_id)
            self._store.append_changes(
                initiative_id,
                [
                    MapChange(
                        at=self._clock(),
                        actor=ACTOR,
                        action="new_version",
                        version=label,
                        node_ids=[],
                        reason=f"Version {label} opened from version {capability_map.version}.",
                        before=[],
                        after=[{"stale": impact}],
                    )
                ],
            )
            return self._view(initiative_id, draft, versions)

    # --- downloads ----------------------------------------------------------------------------

    def export_xlsx(self, initiative_id: str) -> tuple[bytes, str]:
        """The flat Excel workbook of the map and its file name (DR-1, FRM-21, DLV-06)."""
        record = self._repository.get_initiative(initiative_id)
        capability_map = self._store.read_map(initiative_id)
        if capability_map is None:
            raise NoSuchMap
        nodes = tree.tree_order(capability_map.nodes)
        state: Literal["Hypothesis", "Supplied", "Baseline"]
        if capability_map.state == "confirmed":
            state = "Baseline"
        elif capability_map.mode == "generated":
            state = "Hypothesis"
        else:
            state = "Supplied"
        badge: Literal["Reference run", "Live", "Not applicable"]
        if record.reference:
            badge = "Reference run"
        elif capability_map.mode == "generated":
            badge = "Live"
        else:
            badge = "Not applicable"
        about = ExportAbout(
            initiative=record.name,
            deliverable="Capability Map",
            version=capability_map.version or "Not confirmed",
            state=state,
            mode_badge=badge,
            confidential=record.reference,
            generated_on=self._clock()[:10],
        )
        exported = [
            ExportNode(
                id=n.id,
                level=n.level,
                name=n.name,
                parent_id=n.parent_id,
                why=n.why,
                status=n.status,
                origin=n.origin,
                basis=n.basis,
                provenance=n.provenance,
            )
            for n in nodes
        ]
        label = capability_map.version or "unconfirmed"
        return build_export(exported, about), f"capability-map-{_slug(record.name)}-v{label}.xlsx"
