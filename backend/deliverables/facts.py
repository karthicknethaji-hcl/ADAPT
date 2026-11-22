"""What is recorded for an initiative, read once and cheaply (M8 plan v2, decision D-04).

Home counts the ready deliverables and the Deliverables screen lists them; both read these facts and
nothing else decides whether a deliverable exists, so the two cannot disagree. A fact is false, zero
or None when nothing is stored for it. No model is called and nothing is written.
"""

from dataclasses import dataclass

from design import confirm as design_confirm
from design import lines as design_lines
from design.models import Generated, TargetProfile
from design.store import DesignStore
from discover import approve as discover_approve
from discover.stores import KIND_EVIDENCE, DiscoverStore
from frame import tree
from frame.models import CapabilityMap
from frame.store import MapStore
from repository.interface import Repository
from repository.models import InitiativeRecord

KIND_ROLE = "role"
KIND_QUESTION = "clarification"
KIND_STEP = "process_step"


@dataclass(frozen=True)
class ArtefactFacts:
    reference: bool
    synthetic: bool
    capability_map: CapabilityMap | None
    #: The label of the latest confirmed map version ("0.1"), or None before a confirmation.
    map_version: str | None
    map_levels: dict[int, int]
    sources: int
    evidence_units: int
    #: Process steps are stored: the analysis made a process map to read (spec 05).
    steps: int
    #: Discover: the baseline is approved and no later draft is open.
    discover_frozen: bool
    discover_label: str
    discover_draft: bool
    roles: int
    questions: int
    target: TargetProfile | None
    generated: Generated | None
    design_confirmed: bool
    design_frozen: bool
    design_label: str
    design_draft: bool
    requirements: int

    @property
    def map_confirmed(self) -> bool:
        return self.map_version is not None or (
            self.capability_map is not None and self.capability_map.state == "confirmed"
        )


def read_facts(repository: Repository, record: InitiativeRecord) -> ArtefactFacts:
    initiative_id = record.id
    frame = MapStore(repository)
    capability_map = frame.read_map(initiative_id)
    versions = frame.read_versions(initiative_id)
    map_version = versions[-1].version if versions else None
    discover = DiscoverStore(repository).read_versions(initiative_id)
    design = DesignStore(repository)
    design_versions = design.read_versions(initiative_id)
    return ArtefactFacts(
        reference=record.reference,
        synthetic=record.synthetic,
        capability_map=capability_map,
        map_version=map_version,
        map_levels=tree.level_counts(capability_map.nodes) if capability_map else {},
        sources=len(repository.list_uploads(initiative_id)),
        evidence_units=len(repository.list_units(initiative_id, KIND_EVIDENCE)),
        steps=len(repository.list_units(initiative_id, KIND_STEP)),
        discover_frozen=discover_approve.is_frozen(discover),
        discover_label=discover_approve.current_label(discover),
        discover_draft=discover.draft is not None,
        roles=len(repository.list_units(initiative_id, KIND_ROLE)),
        questions=len(repository.list_units(initiative_id, KIND_QUESTION)),
        target=design.read_target(initiative_id).profile,
        generated=design.read_state(initiative_id).generated,
        design_confirmed=design_confirm.is_confirmed(design_versions),
        design_frozen=design_confirm.is_frozen(design_versions),
        design_label=design_confirm.current_label(design_versions),
        design_draft=design_versions.draft is not None,
        requirements=len(design_lines.live(design.requirements(initiative_id))),
    )
