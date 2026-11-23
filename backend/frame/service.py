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
import logging
import re
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Final, Literal

from pydantic import TypeAdapter, ValidationError

from ai.prompt_loader import PromptError, PromptLibrary
from ai.runs import RunRecord, RunService
from ai.verifiers import DEFAULT_FORBIDDEN_TERMS
from ai.verifiers.findings import REJECT
from app.actor import LOCAL_ACTOR
from app.services.origin import has_live_content
from frame import refine, tree
from frame.chat import ChatMessage, ChatRecord, ChatStore, StoredProposal
from frame.errors import (
    ImportRefused,
    MapExists,
    MapFrozen,
    MapNotFrozen,
    NoSuchMap,
    NoSuchProposal,
    NothingToConfirm,
    PdfFailed,
    ProposalRefused,
    ReasonRefused,
    ReasonRequired,
    RefineRequestRefused,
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
from frame.pdf import build_pdf
from frame.pipeline import PIPELINE_ID, ReviewBounds, build_generate_pipeline
from frame.refine_pipeline import PIPELINE_ID as REFINE_PIPELINE_ID
from frame.refine_pipeline import PROMPT_ID as REFINE_PROMPT_ID
from frame.refine_pipeline import build_refine_pipeline
from frame.schemas import (
    ChatFailed,
    ChatMessageView,
    ChatPending,
    ChatView,
    FrameState,
    ImportCheck,
    MapView,
    ProposalView,
    VersionSummary,
)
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
from repository.errors import RecordNotFound, RepositoryError
from repository.interface import Repository
from repository.models import InitiativeRecord

MAX_REASON_CHARS: Final = 300
MAX_REFINE_MESSAGE_CHARS: Final = 2000
NO_LONGER_FITS: Final = "This proposal no longer fits the map, so nothing was changed."
CANNOT_UNDO: Final = "Other changes were made after this one, so it cannot be undone."
_NODES: Final = TypeAdapter(list[CapabilityNode])
MODEL_SOURCE_ID: Final = "MODEL-1"
ACTOR: Final = LOCAL_ACTOR
logger = logging.getLogger(__name__)
# Format characters that draw nothing and arrive with text pasted from a document or a web page.
ZERO_WIDTH: Final = frozenset("\u200b\u2060\u00ad\ufeff")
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


@dataclass(frozen=True)
class _Export:
    """What the two downloads of a map share (DR-1), so the .xlsx and the PDF cannot disagree on
    the nodes, the counts, or the state, badge and version words."""

    nodes: list[ExportNode]
    about: ExportAbout
    framework_line: str | None
    counts: dict[int, int]
    file_stem: str


class FrameService:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        *,
        review_bounds: Callable[[], ReviewBounds | None] = lambda: None,
        clock: Clock = utc_now,
        library: PromptLibrary | None = None,
    ) -> None:
        self._repository = repository
        self._runs = runs
        self._store = MapStore(repository)
        self._chats = ChatStore(repository)
        self._bounds = review_bounds
        self._clock = clock
        #: Read for the Refine prompt's suggested requests and its excluded terms. Without one
        #: there are no suggestions and the product's default excluded terms apply.
        self._library = library
        self._lock = threading.RLock()
        self._suggestion_cache: list[str] | None = None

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
        """Save the form and start the P-04 run (FRM-09). Raises FormRefused or MapExists (nothing
        was saved or started), or RunRefused or RunConflict (the form was saved, so a second try
        needs nothing re-entered, and no run was started)."""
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
                lock=self._lock,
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

    @classmethod
    def read_import(cls, data: bytes) -> ImportResult:
        """What a workbook holds, read once and checked as a map: the file's own checks, then the
        structure check every stored map passes (FRM-11, DR-3), so a file that would be kept and
        then refuse every edit is refused here, with the reason, and nothing is kept."""
        result = read_model(data)
        if not result.ok:
            return result
        findings = [
            finding
            for finding in tree.structure_findings([cls._supplied(node) for node in result.nodes])
            if finding.action == REJECT
        ]
        if not findings:
            return result
        return replace(
            result,
            nodes=(),
            problems=(f"The model is not a four-level map: {tree.describe_findings(findings)}.",),
        )

    @classmethod
    def check_import(
        cls, data: bytes, read: ImportResult | None = None
    ) -> tuple[ImportResult, ImportCheck]:
        """What a workbook holds, with nothing kept (FRM-07)."""
        result = read if read is not None else cls.read_import(data)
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
        read: ImportResult | None = None,
    ) -> CapabilityMap:
        """Keep a supplied model exactly as written (FRM-06 to FRM-08). The bytes are read here,
        never trusted from an earlier request; `read` is the reading of these same bytes made a
        moment ago in this request, so one file is not parsed twice. Raises FormRefused, MapExists
        or ImportRefused; nothing is kept then."""
        clean_name, clean_industry, _ = validate_form("import", name, industry, FrameInputs())
        result = read if read is not None else self.read_import(data)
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
        # The run is read before the map. A run that saves its map between the two reads is then
        # seen as "running" with no map, and the next read shows the map; read the other way round,
        # a finished run with no map would look like a cancelled one.
        latest_run = self._latest_run(initiative_id)
        capability_map = self._store.read_map(initiative_id)
        versions = self._store.read_versions(initiative_id)
        frame = FrameData.model_validate(record.frame) if record.frame else None
        run = None
        stage = "describe"
        if capability_map is not None:
            stage = "confirmed" if capability_map.state == "confirmed" else "review"
        else:
            run = latest_run
            if run is not None and run.status in ("running", "cancelling"):
                stage = "generating"
            elif run is not None and run.status == "failed":
                stage = "failed"
            else:
                run = None
        # The change log is read once for the whole state (it can be long: every Apply logs the
        # whole map as it was).
        changes = self._store.read_changes(initiative_id) if capability_map is not None else []
        view = (
            self._view(initiative_id, capability_map, versions, changes) if capability_map else None
        )
        badge = self._badge(record.reference, capability_map)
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
            live=has_live_content(self._repository, initiative_id),
            chat=self._chat_view(initiative_id, capability_map, len(changes)),
        )

    @staticmethod
    def _badge(
        reference: bool, capability_map: CapabilityMap | None
    ) -> Literal["reference", "live"] | None:
        """The badge of what the screen shows (FND-07, non-negotiable 4). The reference initiative
        is replayed content. A generated map is live. A supplied map has none, until a live Refine
        run has added items to it: then it holds live content and says so."""
        if reference:
            return "reference"
        if capability_map is None:
            return None
        if capability_map.mode == "generated":
            return "live"
        if any(node.origin == "generated" for node in capability_map.nodes):
            return "live"
        return None

    def _latest_run(self, initiative_id: str) -> RunRecord | None:
        runs = [r for r in self._runs.list_runs(initiative_id).runs if r.pipeline == PIPELINE_ID]
        return runs[-1] if runs else None

    def _view(
        self,
        initiative_id: str,
        capability_map: CapabilityMap,
        versions: Sequence[VersionRecord],
        changes: Sequence[MapChange] | None = None,
    ) -> MapView:
        if changes is None:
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
        if not placed:
            return []
        noun = "evidence unit" if placed == 1 else "evidence units"
        return [f"{placed} {noun} placed on the map"]

    # --- changing the map ---------------------------------------------------------------------

    def _working_map(self, initiative_id: str) -> CapabilityMap:
        capability_map = self._store.read_map(initiative_id)
        if capability_map is None:
            raise NoSuchMap
        if capability_map.state == "confirmed":
            raise MapFrozen(capability_map.version)
        return capability_map

    def _retired_ids(self, initiative_id: str) -> frozenset[str]:
        """Every id the change log names: used once, so never given to a new item."""
        return frozenset(
            node_id
            for change in self._store.read_changes(initiative_id)
            for node_id in change.node_ids
        )

    def _commit(
        self,
        initiative_id: str,
        previous: CapabilityMap,
        updated: CapabilityMap,
        changes: Sequence[MapChange],
        undo_also: Callable[[], None] | None = None,
    ) -> None:
        """Keep the new map and log it. The map and its log never disagree: when the log cannot be
        written the map is put back as it was (and `undo_also` takes back anything written for the
        same change) and the error is raised, so a change that is not in the log is not on the map.
        If the putting back fails too, that is logged here: the caller only sees the first error."""
        self._store.write_map(initiative_id, updated)
        try:
            self._store.append_changes(initiative_id, changes)
        except RepositoryError:
            try:
                self._store.write_map(initiative_id, previous)
            except RepositoryError as restore_error:
                logger.error(
                    "The map could not be put back after its change log failed (%s). "
                    "The map and its log may disagree until the next successful change.",
                    type(restore_error).__name__,
                )
            if undo_also is not None:
                try:
                    undo_also()
                except RepositoryError as undo_error:
                    logger.error(
                        "A record written with the change could not be taken back (%s). "
                        "A version record may remain for a map that is not confirmed.",
                        type(undo_error).__name__,
                    )
            raise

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
            after_nodes = {node.id: node for node in new_nodes}
            self._commit(
                initiative_id,
                capability_map,
                updated,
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
            new_nodes, node = tree.add_node(
                nodes, parent_id, name=name, why=why, retired=self._retired_ids(initiative_id)
            )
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

    # --- Refine with AI (FRM-16; spec 02 AIS-18, AIS-19) --------------------------------------
    #
    # The model PROPOSES (a P-12 run stores its verified proposals in the chat), the scripts VERIFY
    # (frame/refine.py), a person APPLIES. Nothing changes the map until Apply, which marks what it
    # touched "Refined", logs the change with the whole map as it was, and can be undone while
    # nothing has been logged since.

    @staticmethod
    def _clean_message(message: str) -> str:
        cleaned = message.replace("\r\n", "\n").replace("\r", "\n").strip()
        # A space pasted from a document or an email (no-break, thin, ideographic) is a space.
        cleaned = "".join(
            " " if ch.isspace() and ch != "\n" else ch for ch in cleaned if ch not in ZERO_WIDTH
        )
        if not cleaned:
            raise RefineRequestRefused("Write what you want changed.")
        if len(cleaned) > MAX_REFINE_MESSAGE_CHARS:
            raise RefineRequestRefused(
                f"The message is longer than {MAX_REFINE_MESSAGE_CHARS} characters."
            )
        if not all(char.isprintable() or char in "\n\t" for char in cleaned):
            raise RefineRequestRefused("The message has a character that cannot be shown.")
        return cleaned

    @staticmethod
    def _scope(nodes: Sequence[CapabilityNode], scope_ids: Sequence[str]) -> list[str]:
        """The ids the request is about. Nothing chosen is the whole map, which is the root."""
        roots = refine.root_ids(nodes)
        if not roots:
            raise RefineRequestRefused("The map has nothing to refine.")
        if not scope_ids:
            return roots[:1]
        known = {node.id for node in nodes}
        chosen = list(dict.fromkeys(scope_ids))
        if any(node_id not in known for node_id in chosen):
            raise RefineRequestRefused("The chosen scope is not on the map.")
        return chosen

    def _store_user_message(self, initiative_id: str, text: str) -> tuple[str, bool]:
        """Store the consultant's message before the run starts, so it comes before the reply. The
        same text sent again straight after (Retry of a failed run) is not stored twice. Returns
        the message id and whether this call stored it."""
        outcome: list[tuple[str, bool]] = []

        def add(chat: ChatRecord) -> ChatRecord:
            last = chat.messages[-1] if chat.messages else None
            if last is not None and last.role == "user" and last.text == text:
                outcome.append((last.id, False))
                return chat
            message = ChatMessage(
                id=chat.next_message_id(), role="user", text=text, at=self._clock()
            )
            outcome.append((message.id, True))
            return chat.with_message(message)

        self._chats.update(initiative_id, add)
        return outcome[0]

    def start_refine(self, initiative_id: str, message: str, scope_ids: Sequence[str]) -> RunRecord:
        """Store the message and start the P-12 run (FRM-16). Raises RefineRequestRefused (a message
        that is blank, too long or not printable; a scope that is not on the map), NoSuchMap,
        MapFrozen, RunRefused or RunConflict (the live-AI switches, or a run is already going).
        Nothing is stored when it raises."""
        cleaned = self._clean_message(message)
        with self._lock:
            capability_map = self._working_map(initiative_id)
            scope = self._scope(capability_map.nodes, scope_ids)
            message_id, stored_now = self._store_user_message(initiative_id, cleaned)
            pipeline = build_refine_pipeline(
                store=self._store,
                chats=self._chats,
                initiative_id=initiative_id,
                user_message=cleaned,
                user_message_id=message_id,
                scope_ids=scope,
                clock=self._clock,
            )
            try:
                return self._runs.start(initiative_id, pipeline)
            except Exception:
                if stored_now:  # no run started, so the message is not left unanswered
                    self._chats.update(initiative_id, lambda chat: chat.without_message(message_id))
                raise

    def _proposal(self, initiative_id: str, proposal_id: str) -> tuple[StoredProposal, ChatMessage]:
        chat = self._chats.read(initiative_id)
        for message in chat.messages:
            for proposal in message.proposals:
                if proposal.id == proposal_id:
                    return proposal, message
        raise NoSuchProposal

    @staticmethod
    def _settled(status: str) -> ProposalRefused:
        return ProposalRefused(f"This proposal was already {status}. Nothing was changed.")

    def _forbidden_terms(self) -> Sequence[str]:
        """The excluded terms for Refine: the prompt's own list, else the product's default."""
        if self._library is not None:
            try:
                terms = self._library.load(REFINE_PROMPT_ID).forbidden_terms
            except PromptError:
                terms = ()
            if terms:
                return terms
        return DEFAULT_FORBIDDEN_TERMS

    def apply_proposal(self, initiative_id: str, proposal_id: str) -> FrameState:
        """Apply a pending proposal (FRM-16). It is checked again against the map as it is now,
        over the whole map: a proposal the map has moved away from is refused and nothing changes.
        What it creates or changes is marked Refined with provenance Edited. The change is logged
        with the whole map as it was, which is what Undo restores. Raises NoSuchMap, MapFrozen,
        NoSuchProposal or ProposalRefused."""
        with self._lock:
            capability_map = self._working_map(initiative_id)
            proposal, message = self._proposal(initiative_id, proposal_id)
            if proposal.status != "pending":
                raise self._settled(proposal.status)
            nodes = capability_map.nodes
            if refine.check_proposal(nodes, proposal, [], forbidden=self._forbidden_terms()):
                raise ProposalRefused(NO_LONGER_FITS)
            try:
                new_nodes, touched, removed = refine.apply_proposal(
                    nodes,
                    proposal,
                    message.run_id or "Not recorded",
                    f"{message.prompt or REFINE_PROMPT_ID} {proposal.id}",
                    self._retired_ids(initiative_id),
                )
            except refine.ProposalError:
                raise ProposalRefused(NO_LONGER_FITS) from None
            if any(f.action == REJECT for f in tree.structure_findings(new_nodes)):
                raise ProposalRefused(NO_LONGER_FITS)
            after = {node.id: node for node in new_nodes}
            self._commit(
                initiative_id,
                capability_map,
                capability_map.model_copy(update={"nodes": new_nodes}),
                [
                    MapChange(
                        at=self._clock(),
                        actor=ACTOR,
                        action="apply",
                        version=capability_map.version,
                        node_ids=[*removed, *touched],
                        reason=proposal.reason,
                        before=[node.model_dump(mode="json") for node in nodes],
                        after=[after[i].model_dump(mode="json") for i in touched if i in after],
                    )
                ],
            )
            logged = len(self._store.read_changes(initiative_id))
            # The card keeps the words the person decided on: what it said of the map as it was.
            title, detail = refine.describe_proposal(nodes, proposal)
            self._chats.update(
                initiative_id,
                lambda chat: chat.with_proposal(
                    proposal_id,
                    status="applied",
                    applied_change_count=logged,
                    title=title,
                    detail=detail,
                ),
            )
            return self.state(initiative_id)

    def discard_proposal(self, initiative_id: str, proposal_id: str) -> FrameState:
        """Discard a pending proposal. The map is not touched. Raises NoSuchMap, MapFrozen,
        NoSuchProposal or ProposalRefused."""
        with self._lock:
            self._working_map(initiative_id)
            proposal, _ = self._proposal(initiative_id, proposal_id)
            if proposal.status != "pending":
                raise self._settled(proposal.status)
            title, detail = refine.describe_proposal(
                self._working_map(initiative_id).nodes, proposal
            )
            self._chats.update(
                initiative_id,
                lambda chat: chat.with_proposal(
                    proposal_id, status="discarded", title=title, detail=detail
                ),
            )
            return self.state(initiative_id)

    def undo_proposal(self, initiative_id: str, proposal_id: str) -> FrameState:
        """Undo an applied proposal (FRM-16): the map as it was before is put back, exactly. Allowed
        only while the change log holds no entry after the Apply; otherwise nothing is restored,
        because that would also undo what was done since. Raises NoSuchMap, MapFrozen,
        NoSuchProposal or ProposalRefused."""
        with self._lock:
            capability_map = self._working_map(initiative_id)
            proposal, _ = self._proposal(initiative_id, proposal_id)
            if proposal.status != "applied":
                raise ProposalRefused(
                    "This proposal has not been applied, so there is nothing to undo. "
                    "Nothing was changed."
                )
            changes = self._store.read_changes(initiative_id)
            if (
                not changes
                or len(changes) != proposal.applied_change_count
                or changes[-1].action != "apply"
            ):
                raise ProposalRefused(CANNOT_UNDO)
            applied = changes[-1]
            try:
                before = _NODES.validate_python(applied.before)
            except ValidationError:
                raise ProposalRefused(
                    "The map as it was before this change cannot be read, so it cannot be undone. "
                    "Nothing was changed."
                ) from None
            now = {node.id: node for node in capability_map.nodes}
            back = {node.id: node for node in before}
            self._commit(
                initiative_id,
                capability_map,
                capability_map.model_copy(update={"nodes": before}),
                [
                    MapChange(
                        at=self._clock(),
                        actor=ACTOR,
                        action="undo",
                        version=capability_map.version,
                        node_ids=applied.node_ids,
                        reason=f"Undid: {proposal.title}"[:MAX_REASON_CHARS],
                        before=[
                            now[i].model_dump(mode="json") for i in applied.node_ids if i in now
                        ],
                        after=[
                            back[i].model_dump(mode="json") for i in applied.node_ids if i in back
                        ],
                    )
                ],
            )
            self._chats.update(
                initiative_id, lambda chat: chat.with_proposal(proposal_id, status="undone")
            )
            return self.state(initiative_id)

    # --- the conversation in the state --------------------------------------------------------

    def _chat_view(
        self, initiative_id: str, capability_map: CapabilityMap | None, logged: int
    ) -> ChatView | None:
        """The Refine conversation, or None when there is no map or it is confirmed."""
        if capability_map is None or capability_map.state == "confirmed":
            return None
        chat = self._chats.read(initiative_id)
        nodes = capability_map.nodes

        def shown(proposal: StoredProposal) -> tuple[str, str]:
            # A waiting proposal is described from the map as it is now, so what a split or a merge
            # will remove is what Apply will remove, even if items were added by hand since the
            # reply came. A settled one keeps the words it was decided on.
            if proposal.status != "pending":
                return proposal.title, proposal.detail
            return refine.describe_proposal(nodes, proposal)

        messages = [
            ChatMessageView(
                id=message.id,
                role=message.role,
                text=message.text,
                at=message.at,
                clarification=message.clarification,
                proposals=[
                    ProposalView(
                        id=proposal.id,
                        op=proposal.op,
                        title=shown(proposal)[0],
                        detail=shown(proposal)[1],
                        status=proposal.status,
                        can_undo=proposal.status == "applied"
                        and proposal.applied_change_count == logged,
                    )
                    for proposal in message.proposals
                ],
            )
            for message in chat.messages
        ]
        pending, failed = (
            self._chat_progress(initiative_id, chat) if chat.messages else (None, None)
        )
        return ChatView(
            messages=messages, suggestions=self._suggestions(), pending=pending, failed=failed
        )

    def _chat_progress(
        self, initiative_id: str, chat: ChatRecord
    ) -> tuple[ChatPending | None, ChatFailed | None]:
        """The latest Refine run while it is running, or its failure when it failed or was
        cancelled and the consultant's last message has no answer."""
        runs = [
            r for r in self._runs.list_runs(initiative_id).runs if r.pipeline == REFINE_PIPELINE_ID
        ]
        if not runs:
            return None, None
        latest = runs[-1]
        if latest.status in ("running", "cancelling"):
            stage = next((s.name for s in latest.stages if s.status == "in_progress"), None)
            status: Literal["running", "cancelling"] = (
                "cancelling" if latest.status == "cancelling" else "running"
            )
            return ChatPending(run_id=latest.run_id, status=status, stage=stage), None
        if chat.messages[-1].role != "user" or latest.status not in (
            "failed",
            "cancelled",
            "partial",
        ):
            return None, None
        if latest.error is not None:
            return None, ChatFailed(
                run_id=latest.run_id,
                message=latest.error.message,
                kept=latest.error.kept,
                retryable=latest.error.retryable,
            )
        return None, ChatFailed(
            run_id=latest.run_id,
            message="The request was cancelled. Nothing was offered.",
            kept="Nothing was changed.",
            retryable=True,
        )

    def _suggestions(self) -> list[str]:
        """The prompt's suggested requests (its meta `suggested_prompt_chips`), or none."""
        if self._library is None:
            return []
        if self._suggestion_cache is not None:  # the state is read every second while pending
            return self._suggestion_cache
        try:
            chips = self._library.load(REFINE_PROMPT_ID).meta.get("suggested_prompt_chips")
        except PromptError:
            return []
        self._suggestion_cache = (
            [chip for chip in chips if isinstance(chip, str)] if isinstance(chips, list) else []
        )
        return self._suggestion_cache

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
            # The version record first: it is replaced by label, so a second try after a failed
            # write converges, and a frozen map never has a missing record.
            self._store.append_version(initiative_id, record)
            self._commit(
                initiative_id,
                capability_map,
                frozen,
                undo_also=lambda: self._store.remove_version(initiative_id, label),
                changes=[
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
            impact = self._dependents(initiative_id)
            self._commit(
                initiative_id,
                capability_map,
                draft,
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

    def _export(self, initiative_id: str) -> _Export:
        """The map as both downloads state it (DR-1). Reads only; nothing is written."""
        record = self._repository.get_initiative(initiative_id)
        capability_map = self._store.read_map(initiative_id)
        if capability_map is None:
            raise NoSuchMap
        versions = self._store.read_versions(initiative_id)
        nodes = tree.tree_order(capability_map.nodes)
        state: Literal["Hypothesis", "Supplied", "Baseline", "Draft"]
        if capability_map.state == "confirmed":
            state = "Baseline"
        elif versions:
            state = "Draft"  # a later version opened from a frozen baseline (FRM-19)
        elif capability_map.mode == "generated":
            state = "Hypothesis"
        else:
            state = "Supplied"
        # The downloads carry the badge the screen carries (DR-1, non-negotiable 4).
        shown = self._badge(record.reference, capability_map)
        badge: Literal["Reference run", "Live", "Not applicable"] = (
            "Reference run"
            if shown == "reference"
            else "Live"
            if shown == "live"
            else "Not applicable"
        )
        live_items = shown == "live" and capability_map.mode != "generated"
        origin: Literal["Hypothesis", "Supplied"] = (
            "Hypothesis" if capability_map.mode == "generated" else "Supplied"
        )
        frozen_on = None
        if state == "Baseline":
            frozen_on = next(
                (v.date for v in versions if v.version == capability_map.version), None
            )
        frame = FrameData.model_validate(record.frame) if record.frame else None
        import_info = frame.import_info if frame else None
        framework_line = None
        if capability_map.mode == "generated" and capability_map.framework is not None:
            named = capability_map.framework.name
            framework_line = (
                "No recognised framework used."
                if named is None
                else f"Structured using {named}: general knowledge, verify externally."
            )
        about = ExportAbout(
            initiative=record.name,
            deliverable="Capability Map",
            version=capability_map.version or "Not confirmed",
            state=state,
            mode_badge=badge,
            confidential=record.reference,
            generated_on=self._clock()[:10],
            origin_note=origin,
            live_items=live_items,
            frozen_on=frozen_on,
            baseline_version=versions[-1].version if state == "Draft" else None,
            source_file=import_info.file
            if import_info and capability_map.mode == "imported"
            else None,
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
        return _Export(
            nodes=exported,
            about=about,
            framework_line=framework_line,
            counts=tree.level_counts(nodes),
            file_stem=f"capability-map-{_slug(record.name)}-v{label}",
        )

    def export_xlsx(self, initiative_id: str) -> tuple[bytes, str]:
        """The flat Excel workbook of the map and its file name (DR-1, FRM-21, DLV-06)."""
        export = self._export(initiative_id)
        return build_export(export.nodes, export.about), f"{export.file_stem}.xlsx"

    def export_pdf(self, initiative_id: str) -> tuple[bytes, str]:
        """The PDF of the map and its file name (DR-1, FRM-21, DLV-06): the same nodes, counts,
        state, badge and version words as the .xlsx; the layout is the design brief's."""
        export = self._export(initiative_id)
        try:
            data = build_pdf(export.nodes, export.about, export.framework_line, export.counts)
        except Exception as error:
            # A boundary: the PDF library raises many kinds of error on text it cannot lay out.
            # The type is logged at error level; the traceback only at debug level, since the
            # message may quote the map.
            logger.error("The PDF could not be made (%s).", type(error).__name__)
            logger.debug("The PDF failure in full.", exc_info=True)
            raise PdfFailed from None
        return data, f"{export.file_stem}.pdf"
