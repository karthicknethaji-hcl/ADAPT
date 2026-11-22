"""The downloads of the Deliverables list (spec 07 DLV-05 to DLV-09; M8): one file for one
deliverable in one format, and Download All. Built by deterministic code from what is stored; no
model is called, nothing is stored, and the same data gives the same bytes (DLV-09).

A deliverable that cannot be downloaded says why in words and nothing is made (DLV-05). A file
states the initiative, deliverable, version, status, output type and Reference run or Live, and
its counts are counted from the rows it holds, the same rows the screen shows (DLV-06). Every file
is an internal working draft, not a client deliverable (decision D-05)."""

from dataclasses import dataclass
from typing import Final

from deliverables import datasets
from deliverables.archive import ArchiveItem, build_archive
from deliverables.datasets import Built, Cover, Sheet
from deliverables.docx_out import build_docx
from deliverables.facts import ArtefactFacts, read_facts
from deliverables.files import build_csv_zip, build_xlsx
from deliverables.names import file_name, slug
from deliverables.rows import LAYER, NO_FORMAT, NOT_RECORDED
from deliverables.schemas import DeliverableRow
from deliverables.service import DeliverableService
from design.service import DesignService
from design.store import DesignStore
from discover.errors import DiscoverError
from discover.findings_service import FindingsService
from discover.service import DiscoverService
from discover.stores import DiscoverStore
from frame.errors import FrameError
from frame.service import FrameService
from frame.workbook import CONFIDENTIAL_MARKING
from repository.errors import RepositoryError
from repository.interface import Repository
from repository.models import InitiativeRecord, Unit

MEDIA_TYPES: Final = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "application/zip",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "zip": "application/zip",
}
_EXTENSIONS: Final = {"csv": "zip"}


class UnknownDeliverable(Exception):
    """No deliverable has that key."""


class NotDownloadable(Exception):
    """The deliverable cannot be downloaded now. The message says why and that nothing was made."""


@dataclass(frozen=True)
class Download:
    content: bytes
    file_name: str
    media_type: str


def _units(repository: Repository, initiative_id: str, kind: str) -> dict[str, Unit]:
    return {unit.id: unit for unit in repository.list_units(initiative_id, kind)}


class DownloadService:
    def __init__(
        self,
        repository: Repository,
        deliverables: DeliverableService,
        frame: FrameService,
        discover: DiscoverService,
        findings: FindingsService,
        design: DesignService,
    ) -> None:
        self._repository = repository
        self._deliverables = deliverables
        self._frame = frame
        self._discover = discover
        self._findings = findings
        self._design = design

    # --- one file -----------------------------------------------------------------------------

    def download(self, initiative_id: str, key: str, fmt: str) -> Download:
        state = self._deliverables.state(initiative_id)
        row = next((item for item in state.rows if item.key == key), None)
        if row is None:
            raise UnknownDeliverable(f"There is no deliverable called {key}. Nothing was made.")
        return self._make(initiative_id, row, fmt)

    def _make(self, initiative_id: str, row: DeliverableRow, fmt: str) -> Download:
        if not row.ready or not row.formats:
            reason = row.reason or NO_FORMAT
            raise NotDownloadable(f"{row.name} cannot be downloaded: {reason}. Nothing was made.")
        if fmt not in {offered.id for offered in row.formats}:
            raise NotDownloadable(
                f"{row.name} has no {fmt} download in this version. Nothing was made."
            )
        record = self._repository.get_initiative(initiative_id)
        if row.key == "map":
            content, name = (
                self._frame.export_pdf(initiative_id)
                if fmt == "pdf"
                else self._frame.export_xlsx(initiative_id)
            )
            return Download(content, name, MEDIA_TYPES[fmt])
        facts = read_facts(self._repository, record)
        built = self._built(record, facts, row)
        version = _version(row.key, facts)
        name = file_name(record.name, row.name, version, _EXTENSIONS.get(fmt, fmt))
        if fmt == "xlsx":
            return Download(build_xlsx(built), name, MEDIA_TYPES["xlsx"])
        if fmt == "csv":
            stem = name.removesuffix(".zip")
            return Download(build_csv_zip(built, stem), name, MEDIA_TYPES["csv"])
        if fmt == "docx":
            return Download(build_docx(built), name, MEDIA_TYPES["docx"])
        raise NotDownloadable(
            f"{row.name} has no {fmt} download in this version. Nothing was made."
        )

    # --- Download All -------------------------------------------------------------------------

    def download_all(self, initiative_id: str) -> Download:
        state = self._deliverables.state(initiative_id)
        items: list[ArchiveItem] = []
        for row in state.rows:
            if not row.ready or not row.formats:
                items.append(ArchiveItem(row.name, None, None, row.reason or NO_FORMAT))
                continue
            try:
                made = self._make(initiative_id, row, row.formats[0].id)
            except (NotDownloadable, RepositoryError, FrameError, DiscoverError) as error:
                items.append(ArchiveItem(row.name, None, None, str(error)))
                continue
            items.append(ArchiveItem(row.name, made.file_name, made.content, None))
        if all(item.content is None for item in items):
            raise NotDownloadable(
                "No deliverable can be downloaded yet: each is not created, or has no download "
                "format in this version. Nothing was made."
            )
        name = f"{slug(state.name)}_All-deliverables.zip"
        return Download(build_archive(items), name, MEDIA_TYPES["zip"])

    # --- what a file holds --------------------------------------------------------------------

    def _built(self, record: InitiativeRecord, facts: ArtefactFacts, row: DeliverableRow) -> Built:
        initiative_id = record.id
        key = row.key
        sheets: list[Sheet]
        counts: list[tuple[str, int]]
        if key == "hierarchy":
            nodes = facts.capability_map.nodes if facts.capability_map is not None else []
            sheets = [datasets.hierarchy(nodes)]
            counts = [("Items", len(nodes))]
        elif key == "sources":
            discover = self._discover.state(initiative_id)
            sheets = [datasets.sources(discover)]
            counts = [("Sources", len(discover.sources))]
            if discover.totals.pages is not None:
                counts.append(("Pages", discover.totals.pages))
        elif key in ("steps", "process"):
            findings = self._discover.state(initiative_id).findings
            if findings is None:
                raise NotDownloadable(f"{row.name} could not be read. Nothing was made.")
            kept = sum(1 for step in findings.steps if step.review != "rejected")
            quotes = {
                unit.id: unit.excerpt
                for unit in self._repository.list_units(initiative_id, "process_step")
            }
            if key == "steps":
                sheets = [datasets.steps(findings, quotes)]
                counts = [("Steps", kept), ("Rejected steps", len(findings.steps) - kept)]
            else:
                sheets = [*datasets.process_sheets(findings), datasets.steps(findings, quotes)]
                counts = [
                    ("Stages", len(findings.stages)),
                    ("Roles", len(findings.lanes)),
                    ("Steps", kept),
                    ("Rejected steps", len(findings.steps) - kept),
                    ("Flows", len(findings.flows)),
                    ("Handovers", len(findings.handovers)),
                ]
        elif key == "coverage":
            coverage = self._findings.coverage(initiative_id)
            sheets = [datasets.coverage(coverage)]
            counts = [("Capabilities checked", sum(group.total for group in coverage.groups))]
        elif key == "items":
            gaps = self._findings.gaps(initiative_id)
            sheets = [
                datasets.open_items(gaps, _units(self._repository, initiative_id, "open_item"))
            ]
            counts = [("Open items", len(gaps.items))]
        elif key == "questions":
            gaps = self._findings.gaps(initiative_id)
            units = _units(self._repository, initiative_id, "clarification")
            sheets = [datasets.questions(gaps, units)]
            counts = [("Questions", len(gaps.questions))]
        elif key == "roles":
            roles = self._findings.roles(initiative_id)
            by_kind = {
                kind: _units(self._repository, initiative_id, kind)
                for kind in ("role", "raci_cell", "rule", "role_conflict")
            }
            duties = [
                (role, self._findings.role_details(initiative_id, role.id).responsibilities)
                for role in roles.roles
            ]
            sheets = datasets.roles_sheets(roles, by_kind, duties)
            counts = [
                ("RACI rows", len(roles.rows)),
                (
                    "Lines in the RACI sheet",
                    sum(max(1, sum(len(c.letters) for c in r.cells)) for r in roles.rows),
                ),
                ("Roles", len(roles.roles)),
                ("Rules", len(roles.rules)),
                ("Conflicts", len(roles.conflicts)),
            ]
        elif key == "target":
            profile = self._design.state(initiative_id).target
            if profile is None:
                raise NotDownloadable(f"{row.name} could not be read. Nothing was made.")
            sheets = [datasets.target(profile)]
            counts = [("Target solutions", 1)]
        elif key in ("fitgap", "requirements"):
            lines = self._design.state(initiative_id).lines
            if key == "fitgap":
                sheets = [datasets.fit_gap(lines)]
                counts = [("Fit-gap lines", len(lines))]
            else:
                sheets = [datasets.requirements(lines)]
                counts = [("Requirements", len(lines))]
        else:
            raise NotDownloadable(f"{row.name} has no download in this version. Nothing was made.")
        cover = Cover(
            initiative=record.name,
            deliverable=row.name,
            version=_version(key, facts),
            status=row.status,
            output_type=row.output_type,
            mode="Reference run"
            if record.reference
            else "Synthetic"
            if record.synthetic
            else "Live",
            date=self._recorded_date(initiative_id, key, facts),
            counts=tuple(counts),
            layer=LAYER,
            handling=CONFIDENTIAL_MARKING if record.reference else None,
        )
        return Built(cover=cover, sheets=tuple(sheets))

    def _recorded_date(self, initiative_id: str, key: str, facts: ArtefactFacts) -> str:
        """A date only where a version record holds one; otherwise "Not recorded"."""
        if key in ("steps", "process", "coverage", "items", "roles", "questions"):
            if not facts.discover_frozen:
                return NOT_RECORDED
            versions = DiscoverStore(self._repository).read_versions(initiative_id).versions
            found = next((v.date for v in versions if v.version == facts.discover_label), None)
            return found or NOT_RECORDED
        if key in ("fitgap", "requirements") and facts.design_frozen:
            confirmed = DesignStore(self._repository).read_versions(initiative_id).versions
            dated = next((v.date for v in confirmed if v.version == facts.design_label), None)
            return dated or NOT_RECORDED
        return NOT_RECORDED


def _version(key: str, facts: ArtefactFacts) -> str:
    """The version a file states: the one recorded for the artefact, or "Not recorded"."""
    if key in ("map", "hierarchy"):
        return facts.map_version or NOT_RECORDED
    if key in ("steps", "process", "coverage", "items", "roles", "questions"):
        recorded = facts.discover_frozen or facts.discover_draft
        return facts.discover_label if recorded else NOT_RECORDED
    if key in ("fitgap", "requirements"):
        recorded = facts.design_frozen or facts.design_draft
        return facts.design_label if recorded else NOT_RECORDED
    return NOT_RECORDED


__all__ = ["Download", "DownloadService", "NotDownloadable", "UnknownDeliverable"]
