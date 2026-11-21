"""Refine with AI on the Process Map: ask, read, Apply, Discard, Undo (spec 05 DIS-38; spec 02
AIS-18, AIS-19; M5 plan sections 2, 4 and 5). It follows the Frame Refine (`frame/service.py`).

The model PROPOSES (a P-12 run stores its verified proposals in the conversation), the scripts
VERIFY (`refine_pipeline.py`), a person APPLIES. Nothing changes the map until Apply. Apply
performs the change through the existing edit modules (`refine_apply.py`), after the one place
the Process Map decides whether it can be changed (`DiscoverService.ensure_editable`: the approval
of the baseline freezes it there). Asking is allowed on a frozen map; applying is not.

Rules, each tested:
- R1: a Refine call on an initiative that holds a source not known to be synthetic is refused with
  the guard's exact text while the switch is off, and no model call is made. The reference
  initiative is refused by the run service unless LIVE_AI_ON_REFERENCE_DATA is set.
- One active refine run per initiative. An analysis that is running blocks Apply and Undo (the
  Process Map is not changed while it runs), and a refine run that is still being answered does too,
  so a proposal is never applied against a map the next answer has not been checked against.
- One press acts once: a proposal that is applied, discarded or undone is refused a second time.
- An Apply is refused, in plain words, if what the proposal touches has changed since it was offered
  or no longer passes the checks. An Undo is refused if the units it changed have changed since.
- If the conversation cannot be written after the map was, the map is put back as it was.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] The checks, the refusals and the blocks on Apply happen before anything is written, and the
  consultant's message is stored only after the request is accepted; a message whose run could not
  start is taken back (the Frame pattern).
- [P] Discard changes nothing but the conversation, so it is allowed while the map is frozen.
- [P] A pending proposal's title is described from the map as it is now, so a step whose
  description was edited since reads as it does on the map; a settled one keeps its words.
- [P] Start, Apply, Discard and Undo hold the initiative's one shared lock (`discover.locks`), the
  same lock the Discover service's edits and approval take, and Apply and Undo check the freeze
  INSIDE it, so an approval cannot slip in between the check and the write (M5 review, finding 3).
- [P] A write of one changed unit goes through `update_unit` and of one added unit through
  `put_unit`, which hold the file's lock, so a change made to another unit at the same moment is not
  overwritten. A change to several units replaces the kind's list, as the person's edits do.
"""

import logging
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Final, Literal, Protocol

from ai.prompt_loader import PromptError, PromptLibrary
from ai.runs import RunRecord, RunService
from ai.runs.models import ACTIVE_STATUSES
from ai.verifiers import DEFAULT_FORBIDDEN_TERMS
from ai.verifiers.ran import VerifierRun
from discover import refine_context
from discover.edit_errors import EditConflict, EditRefused
from discover.errors import AllowListUnreadable, DiscoverError
from discover.guard import DEFAULT_ALLOW_LIST_PATH, live_ai_decision
from discover.ingest import DiscoverIngest
from discover.locks import initiative_lock
from discover.map_context import MapContext
from discover.models import SourceRecord
from discover.refine_apply import (
    NO_LONGER_FITS,
    Plan,
    applied_record,
    offer_fingerprint,
    plan_apply,
    plan_undo,
    touched_fingerprint,
)
from discover.refine_capabilities import CAPABILITIES, visible_pills
from discover.refine_errors import NOTHING_CHANGED, NoSuchProposal, RefineConflict, RefineRefused
from discover.refine_pipeline import (
    PIPELINE_ID,
    PROMPT_ID,
    build_refine_pipeline,
    check_proposal,
    describe_proposal,
    op_from_stored,
)
from discover.refine_schemas import (
    RefineBody,
    RefineFailed,
    RefineMessageView,
    RefinePending,
    RefineProposalView,
    RefineState,
)
from discover.refine_store import (
    ChatMessage,
    ChatRecord,
    RefineChatStore,
    StoredProposal,
    StoredScope,
)
from discover.stores import KIND_STEP, DiscoverStore
from frame.service import MAX_REFINE_MESSAGE_CHARS, ZERO_WIDTH
from repository.clock import Clock, utc_now
from repository.interface import Repository
from repository.models import Unit

logger = logging.getLogger(__name__)

REFUSED_ASKING: Final = (
    "A request is already being answered. Wait for it to end, or cancel it." + NOTHING_CHANGED
)
REFUSED_ANALYSIS: Final = (
    "An analysis is running, so the map cannot be asked about or changed now." + NOTHING_CHANGED
)
APPLY_WAITS: Final = (
    "A request is still being answered. Wait for it to end, then apply." + NOTHING_CHANGED
)
MOVED_ON: Final = (
    "What this proposal changes has changed since it was made, so it was not applied."
    + NOTHING_CHANGED
)
NOT_APPLIED: Final = (
    "This proposal has not been applied, so there is nothing to undo." + NOTHING_CHANGED
)
CANNOT_WRITE_CHAT: Final = (
    "The conversation could not be saved, so the change was taken back." + NOTHING_CHANGED
)

ChatChange = Callable[[ChatRecord], ChatRecord]


class EditGate(Protocol):
    """What the service needs of the Discover service: the one place the Process Map decides
    whether it can be changed. It raises a DiscoverError with a plain reason when it cannot."""

    def ensure_editable(self, initiative_id: str) -> None: ...


def _settled(status: str) -> RefineConflict:
    return RefineConflict(f"This proposal was already {status}." + NOTHING_CHANGED)


class DiscoverRefineService:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        discover: EditGate,
        *,
        library: PromptLibrary,
        switch_on: bool,
        allow_list_path: Path = DEFAULT_ALLOW_LIST_PATH,
        capabilities: dict[int, frozenset[str]] | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self._repository = repository
        self._runs = runs
        self._discover = discover
        self._library = library
        self._switch_on = switch_on
        self._allow_list_path = allow_list_path
        self._capabilities = CAPABILITIES if capabilities is None else capabilities
        self._clock = clock
        self._store = DiscoverStore(repository, clock=clock)
        self._ingest = DiscoverIngest(repository, clock=clock, allow_list_path=allow_list_path)
        self._chats = RefineChatStore(repository)

    # --- asking -------------------------------------------------------------------------------

    @staticmethod
    def _clean_message(message: str) -> str:
        cleaned = message.replace("\r\n", "\n").replace("\r", "\n").strip()
        # A space pasted from a document or an email (no-break, thin, ideographic) is a space.
        cleaned = "".join(
            " " if ch.isspace() and ch != "\n" else ch for ch in cleaned if ch not in ZERO_WIDTH
        )
        if not cleaned:
            raise RefineRefused("Write what you want changed.")
        if len(cleaned) > MAX_REFINE_MESSAGE_CHARS:
            raise RefineRefused(
                f"The message is longer than {MAX_REFINE_MESSAGE_CHARS} characters."
            )
        if not all(char.isprintable() or char in "\n\t" for char in cleaned):
            raise RefineRefused("The message has a character that cannot be shown.")
        return cleaned

    def _runs_of(self, initiative_id: str) -> list[RunRecord]:
        return self._runs.list_runs(initiative_id).runs

    def _refuse_if_busy(self, initiative_id: str, *, applying: bool) -> None:
        """A request being answered, or an analysis that is running, blocks what would change the
        map. `applying` says which refusal to word."""
        for run in self._runs_of(initiative_id):
            if run.status not in ACTIVE_STATUSES:
                continue
            if run.pipeline == PIPELINE_ID:
                raise RefineConflict(APPLY_WAITS if applying else REFUSED_ASKING)
            raise RefineConflict(REFUSED_ANALYSIS)

    def _sources(self, initiative_id: str) -> list[SourceRecord]:
        return refine_context.sources_of(self._repository, self._ingest, initiative_id)

    def _live_ai_refusal(self, initiative_id: str) -> str | None:
        """The R1 guard's own text when real pages may not be sent, else None."""
        try:
            decision = live_ai_decision(
                [source.sha256 for source in self._sources(initiative_id)],
                switch_on=self._switch_on,
                allow_list_path=self._allow_list_path,
            )
        except AllowListUnreadable as error:
            return str(error)
        return None if decision.allowed else decision.reason

    def _store_user_message(
        self, initiative_id: str, text: str, scope: StoredScope
    ) -> tuple[str, bool]:
        """Store the consultant's message before the run starts, so it comes before the reply. The
        same text with the same scope sent again straight after (Retry of a failed run) is not
        stored twice. Returns the message id and whether this call stored it."""
        outcome: list[tuple[str, bool]] = []

        def add(chat: ChatRecord) -> ChatRecord:
            last = chat.messages[-1] if chat.messages else None
            if (
                last is not None
                and last.role == "user"
                and last.text == text
                and last.scope == scope
            ):
                outcome.append((last.id, False))
                return chat
            message = ChatMessage(
                id=chat.next_message_id(), role="user", text=text, at=self._clock(), scope=scope
            )
            outcome.append((message.id, True))
            return chat.with_message(message)

        self._chats.update(initiative_id, add)
        return outcome[0]

    def start(self, initiative_id: str, body: RefineBody) -> RunRecord:
        """Store the message and start the P-12 run. Raises RefineRefused (a message that is blank,
        too long or not printable; a scope that is not on the map), RefineConflict (live AI is off
        for this data, a request is already being answered, an analysis is running), EditConflict
        (there is no process map yet), RunRefused or RunConflict (the live-AI switches), or a
        RepositoryError. Nothing is stored when it raises."""
        cleaned = self._clean_message(body.message)
        scope = StoredScope(kind=body.scope.kind, ids=body.scope.ids)
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            self._refuse_if_busy(initiative_id, applying=False)
            refusal = self._live_ai_refusal(initiative_id)
            if refusal is not None:
                raise RefineConflict(refusal)
            mapped = refine_context.read_map(self._repository, self._store, initiative_id)
            step_ids = refine_context.step_ids_in_scope(mapped, scope)
            message_id, stored_now = self._store_user_message(initiative_id, cleaned, scope)
            sources = self._sources(initiative_id)
            pipeline = build_refine_pipeline(
                repository=self._repository,
                store=self._store,
                ingest=self._ingest,
                chats=self._chats,
                initiative_id=initiative_id,
                user_message=cleaned,
                user_message_id=message_id,
                scope=scope,
                step_ids=step_ids,
                non_synthetic_sources=sum(1 for source in sources if not source.synthetic),
                switch_on=self._switch_on,
                clock=self._clock,
            )
            try:
                return self._runs.start(initiative_id, pipeline)
            except Exception:
                if stored_now:  # no run started, so the message is not left unanswered
                    self._chats.update(initiative_id, lambda chat: chat.without_message(message_id))
                raise

    # --- reading ------------------------------------------------------------------------------

    def _prompt_version(self) -> int | None:
        try:
            return self._library.active_version(PROMPT_ID)
        except PromptError:
            return None

    def _read_map_or_none(self, initiative_id: str) -> MapContext | None:
        try:
            return refine_context.read_map(self._repository, self._store, initiative_id)
        except EditConflict:
            return None

    def _cannot_apply(self, initiative_id: str) -> str | None:
        """Why a proposal cannot be applied or undone now, or None when it can."""
        try:
            self._discover.ensure_editable(initiative_id)
            self._refuse_if_busy(initiative_id, applying=True)
        except DiscoverError as error:
            return str(error)
        return None

    def state(self, initiative_id: str) -> RefineState:
        """The conversation, the pills and the run state. Raises RecordNotFound for an initiative
        that does not exist. Reads only."""
        self._repository.get_initiative(initiative_id)
        chat = self._chats.read(initiative_id)
        mapped = self._read_map_or_none(initiative_id)
        reason = self._cannot_apply(initiative_id)
        units: dict[str, list[Unit]] = {}

        def current(kind: str) -> list[Unit]:
            if kind not in units:
                units[kind] = self._repository.list_units(initiative_id, kind)
            return units[kind]

        def can_undo(proposal: StoredProposal) -> bool:
            applied = proposal.applied
            if proposal.status != "applied" or applied is None or reason is not None:
                return False
            now = touched_fingerprint(current(applied.kind), applied.touched_ids)
            return now == applied.fingerprint_after

        def words(proposal: StoredProposal) -> tuple[str, str]:
            if proposal.status == "pending" and mapped is not None:
                return describe_proposal(mapped, proposal)
            return proposal.title, proposal.detail

        messages = [
            RefineMessageView(
                id=message.id,
                role=message.role,
                text=message.text,
                at=message.at,
                scope=message.scope,
                clarification=message.clarification,
                proposals=[
                    RefineProposalView(
                        id=proposal.id,
                        op=proposal.op,
                        title=words(proposal)[0],
                        detail=words(proposal)[1],
                        reason=proposal.reason,
                        status=proposal.status,
                        can_undo=can_undo(proposal),
                    )
                    for proposal in message.proposals
                ],
            )
            for message in chat.messages
        ]
        version = self._prompt_version()
        pending, failed = self._progress(initiative_id, chat)
        return RefineState(
            messages=messages,
            pills=visible_pills(version, self._capabilities),
            pending=pending,
            failed=failed,
            can_apply=reason is None,
            cannot_apply_reason=reason,
            prompt_version=version,
        )

    def _progress(
        self, initiative_id: str, chat: ChatRecord
    ) -> tuple[RefinePending | None, RefineFailed | None]:
        """The latest refine run while it is running, or its failure when it failed or was
        cancelled and the consultant's last message has no answer."""
        runs = [run for run in self._runs_of(initiative_id) if run.pipeline == PIPELINE_ID]
        if not runs:
            return None, None
        latest = runs[-1]
        if latest.status in ("running", "cancelling"):
            stage = next((s.name for s in latest.stages if s.status == "in_progress"), None)
            status: Literal["running", "cancelling"] = (
                "cancelling" if latest.status == "cancelling" else "running"
            )
            return RefinePending(run_id=latest.run_id, status=status, stage=stage), None
        unanswered = bool(chat.messages) and chat.messages[-1].role == "user"
        if not unanswered or latest.status not in ("failed", "cancelled", "partial"):
            return None, None
        if latest.error is not None:
            return None, RefineFailed(
                run_id=latest.run_id,
                message=latest.error.message,
                kept=latest.error.kept,
                retryable=latest.error.retryable,
            )
        return None, RefineFailed(
            run_id=latest.run_id,
            message="The request was cancelled. Nothing was offered.",
            kept="Nothing was changed.",
            retryable=True,
        )

    # --- Apply, Discard, Undo -----------------------------------------------------------------

    def _proposal(self, initiative_id: str, proposal_id: str) -> tuple[StoredProposal, ChatMessage]:
        found = self._chats.read(initiative_id).find_proposal(proposal_id)
        if found is None:
            raise NoSuchProposal
        return found

    def _write(
        self, initiative_id: str, kind: str, before: Sequence[Unit], after: Sequence[Unit]
    ) -> None:
        """Keep `after` in place of `before` in the least way that holds the file's lock: one
        changed unit through `update_unit`, one added unit through `put_unit`, else the list."""
        was = {unit.id: unit for unit in before}
        changed = [
            unit for unit in after if unit.id in was and unit.to_json() != was[unit.id].to_json()
        ]
        same_ids = [unit.id for unit in after] == [unit.id for unit in before]
        if same_ids and len(changed) == 1:
            target = changed[0]

            def swap(current: Unit) -> Unit:
                if current.to_json() != was[target.id].to_json():
                    raise RefineConflict(MOVED_ON)
                return target

            self._repository.update_unit(initiative_id, kind, target.id, swap)
        elif len(after) == len(before) + 1 and [u.id for u in after[:-1]] == [u.id for u in before]:
            self._repository.put_unit(initiative_id, after[-1])
        else:
            self._repository.replace_units(initiative_id, kind, after)

    def _write_with_chat(
        self,
        initiative_id: str,
        kind: str,
        before: Sequence[Unit],
        after: Sequence[Unit],
        chat_change: ChatChange,
    ) -> None:
        """Write the units, then the conversation; if the conversation cannot be written the units
        are put back as they were and the error is raised."""
        self._write(initiative_id, kind, before, after)
        try:
            self._chats.update(initiative_id, chat_change)
        except Exception:
            try:
                self._repository.replace_units(initiative_id, kind, before)
            except Exception as restore_error:  # noqa: BLE001 - logged; the first error is raised
                logger.error(
                    "A change to the process map could not be taken back (%s). The map may hold "
                    "a change the conversation does not record.",
                    type(restore_error).__name__,
                )
            raise

    def _facts_everywhere(self, initiative_id: str, mapped: MapContext) -> refine_context.Facts:
        """At Apply the scope was checked when the proposal was offered; the checks run again over
        every step that is not rejected, and the units those steps cite."""
        ids = [step.id for step in mapped.steps if step.review != "rejected"]
        roles = {source.id: source.role for source in self._sources(initiative_id)}
        return refine_context.facts_for(mapped, ids, roles)

    def apply(self, initiative_id: str, proposal_id: str) -> RefineState:
        """Apply a pending proposal. It is checked again against the map as it is now: a proposal
        the map has moved away from is refused and nothing changes. Raises NoSuchProposal,
        RefineConflict, EditRefused or EditConflict (from the edit rules and the freeze)."""
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            self._discover.ensure_editable(initiative_id)
            self._refuse_if_busy(initiative_id, applying=True)
            proposal, message = self._proposal(initiative_id, proposal_id)
            if proposal.status != "pending":
                raise _settled(proposal.status)
            mapped = refine_context.read_map(self._repository, self._store, initiative_id)
            if offer_fingerprint(mapped, proposal) != proposal.fingerprint:
                raise RefineConflict(MOVED_ON)
            at = self._clock()
            prompt_id = message.prompt_id or PROMPT_ID
            version = message.prompt_version
            created_by = (
                f"prompt:{prompt_id}@v{version}" if version is not None else f"prompt:{prompt_id}"
            )
            checked = check_proposal(
                mapped,
                self._facts_everywhere(initiative_id, mapped),
                op_from_stored(proposal),
                proposal.id,
                forbidden=DEFAULT_FORBIDDEN_TERMS,
                run=VerifierRun(),
                at=at,
                created_by=created_by,
                run_id=message.run_id or "Not recorded",
            )
            if checked.proposal is None:
                raise RefineConflict(NO_LONGER_FITS)
            try:
                plan = plan_apply(
                    mapped,
                    proposal,
                    at=at,
                    run_id=message.run_id or "Not recorded",
                    created_by=created_by,
                )
            except EditRefused as error:
                raise RefineConflict(str(error)) from None
            title, detail = describe_proposal(mapped, proposal)
            record = applied_record(plan, at=at)
            before = self._kind_units(mapped, plan)
            self._write_with_chat(
                initiative_id,
                plan.kind,
                before,
                plan.after,
                lambda chat: chat.with_proposal(
                    proposal_id, status="applied", applied=record, title=title, detail=detail
                ),
            )
            return self.state(initiative_id)

    @staticmethod
    def _kind_units(mapped: MapContext, plan: Plan) -> tuple[Unit, ...]:
        return mapped.step_units if plan.kind == KIND_STEP else mapped.flow_units

    def discard(self, initiative_id: str, proposal_id: str) -> RefineState:
        """Discard a pending proposal. The map is not touched. Raises NoSuchProposal or
        RefineConflict."""
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            proposal, _ = self._proposal(initiative_id, proposal_id)
            if proposal.status != "pending":
                raise _settled(proposal.status)
            mapped = self._read_map_or_none(initiative_id)
            title, detail = (
                describe_proposal(mapped, proposal)
                if mapped is not None
                else (proposal.title, proposal.detail)
            )
            self._chats.update(
                initiative_id,
                lambda chat: chat.with_proposal(
                    proposal_id, status="discarded", title=title, detail=detail
                ),
            )
            return self.state(initiative_id)

    def undo(self, initiative_id: str, proposal_id: str) -> RefineState:
        """Undo an applied proposal: the units it changed are put back exactly as they were, and
        what it made is withdrawn as a recorded removal. Allowed only while those units are as the
        Apply left them. Raises NoSuchProposal, RefineConflict or EditConflict (the freeze)."""
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            self._discover.ensure_editable(initiative_id)
            self._refuse_if_busy(initiative_id, applying=True)
            proposal, _ = self._proposal(initiative_id, proposal_id)
            if proposal.status != "applied" or proposal.applied is None:
                raise RefineConflict(NOT_APPLIED)
            kind = proposal.applied.kind
            now = self._repository.list_units(initiative_id, kind)
            try:
                after = plan_undo(proposal, now, at=self._clock())
            except EditRefused as error:
                raise RefineConflict(str(error)) from None
            self._write_with_chat(
                initiative_id,
                kind,
                now,
                after,
                lambda chat: chat.with_proposal(proposal_id, status="undone"),
            )
            return self.state(initiative_id)


__all__ = ["DiscoverRefineService", "EditGate"]
