"""Refine with AI on the Roles and RACI tab and on the workshop questions: ask, read, Apply,
Discard, Undo (M6c; spec 05 DIS-45; spec 02 AIS-18, AIS-19; prompts p12.refine_roles and
p12.refine_questions). It follows the Refine of the Process Map (`refine_service.py`,
`refine_pipeline.py`) and shares its wording rules.

The model PROPOSES (a P-12 run stores its verified proposals in the conversation), the scripts
VERIFY (`findings_refine_ops.check_*`), a person APPLIES. Nothing changes the stored units until
Apply, and Apply goes through the one freeze rule of the Process Map (`ensure_editable`): asking is
allowed on a frozen baseline, applying is not.

Rules, each tested:
- One active refine run per initiative; an analysis or an extraction that is running blocks asking,
  Apply and Undo.
- One press acts once: a proposal that is applied, discarded or undone is refused a second time.
- An Apply is refused, in plain words, if what the proposal touches has changed since it was offered
  or no longer passes the checks. An Undo is refused unless the units of that kind are exactly as
  the Apply left them.
- If the conversation cannot be written after the units were, the units are put back.
- A proposal the scripts reject is never offered: the message says so, in rules and ids and never in
  the model's words, and the run record lists each.
"""

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Final, Literal

from pydantic import JsonValue

from ai.prompt_loader import PromptError, PromptLibrary, RenderedPrompt, json_input
from ai.runs import PipelineDef, RunContext, RunFailed, RunRecord, RunService, StageDef
from ai.runs.context import ParsedReply
from ai.runs.models import ACTIVE_STATUSES
from ai.verifiers import DEFAULT_FORBIDDEN_TERMS, Finding
from ai.verifiers.ran import VerifierRun
from discover import asks, gaps_read
from discover.edit_errors import EditConflict, EditRefused
from discover.errors import DiscoverError
from discover.findings_refine_ops import (
    MOVED_ON,
    NO_LONGER_FITS,
    NOT_AS_LEFT,
    QUESTIONS_OPS,
    ROLES_OPS,
    Checked,
    Plan,
    QuestionsRefineReply,
    QuestionsSnapshot,
    RolesRefineReply,
    RolesSnapshot,
    check_questions,
    check_roles,
    describe_questions,
    describe_roles,
    kind_fingerprint,
    offer_fingerprint_questions,
    offer_fingerprint_roles,
    plan_questions,
    plan_roles,
    questions_context,
    roles_context,
)
from discover.findings_refine_store import (
    Applied,
    ChatMessage,
    ChatRecord,
    Failed,
    FindingsChatStore,
    FindingsRefineState,
    MessageView,
    Pending,
    ProposalView,
    RefineBody,
    ScopeKind,
    StoredProposal,
    StoredScope,
)
from discover.findings_service import FindingsService
from discover.locks import initiative_lock
from discover.refine_errors import NOTHING_CHANGED, NoSuchProposal, RefineConflict, RefineRefused
from discover.refine_pipeline import (
    WORDING_FAILED,
    _reasons,
    not_offered_line,
    reply_text_findings,
)
from discover.stage_rules import profile_rule_types
from frame.refine_pipeline import STAGE_ASKING, STAGE_CHECKING, STAGE_COLLECTING
from frame.service import MAX_REFINE_MESSAGE_CHARS, ZERO_WIDTH
from repository.clock import Clock, utc_now
from repository.interface import Repository
from repository.models import Unit

logger = logging.getLogger(__name__)

PROMPTS: Final[Mapping[str, str]] = {
    "roles": "p12.refine_roles",
    "questions": "p12.refine_questions",
}
PIPELINES: Final[Mapping[str, str]] = {"roles": "P-12-roles", "questions": "P-12-questions"}
MAX_TOKENS: Final = 4000
RECENT_MESSAGES: Final = 6
NO_EARLIER_MESSAGES: Final = "(no earlier messages)"
ORDER_RECORD: Final = gaps_read.ORDER_RECORD

REFUSED_ASKING: Final = (
    "A request is already being answered. Wait for it to end, or cancel it." + NOTHING_CHANGED
)
REFUSED_BUSY: Final = (
    "An analysis or an extraction is running, so this cannot be asked about or changed now."
    + NOTHING_CHANGED
)
APPLY_WAITS: Final = (
    "A request is still being answered. Wait for it to end, then apply." + NOTHING_CHANGED
)
NOT_APPLIED: Final = (
    "This proposal has not been applied, so there is nothing to undo." + NOTHING_CHANGED
)
CANNOT_WRITE_CHAT: Final = (
    "The conversation could not be saved, so the change was taken back." + NOTHING_CHANGED
)
NOTHING_TO_ASK: Final = (
    "There is nothing to ask about yet: roles, rules and RACI have not been extracted."
    + NOTHING_CHANGED
)


@dataclass(frozen=True)
class Capability:
    """What each prompt version can pass, and the suggested requests that rely on it. Data, not
    logic: a version with no row has no pills (fail closed), as on the Process Map."""

    ops: Mapping[int, frozenset[str]]
    pills: tuple[tuple[str, frozenset[str]], ...]

    def visible(self, version: int | None) -> list[str]:
        if version is None or version not in self.ops:
            return []
        can = self.ops[version]
        return [label for label, relies in self.pills if relies <= can]


CAPABILITIES: Final[Mapping[str, Capability]] = {
    "roles": Capability(
        {1: ROLES_OPS},
        (
            ("Find rows with no Accountable role", frozenset({"set_letter", "add_comment"})),
            ("Check the Must-Have values", frozenset({"set_must_have", "add_comment"})),
            ("Check the rule types", frozenset({"change_rule_type", "add_comment"})),
        ),
    ),
    "questions": Capability(
        {1: QUESTIONS_OPS},
        (
            ("Merge questions that ask the same thing", frozenset({"merge", "reword"})),
            ("Reword for the client", frozenset({"reword"})),
            ("Put High priority first", frozenset({"reorder", "change_priority"})),
        ),
    ),
}


def _escape_angles(text: str) -> str:
    return text.replace("<", "\\u003c").replace(">", "\\u003e")


def history_lines(chat: ChatRecord, current_id: str) -> str:
    earlier = [m for m in chat.messages if m.id != current_id][-RECENT_MESSAGES:]
    if not earlier:
        return NO_EARLIER_MESSAGES
    return "\n".join(
        f"{'Consultant' if m.role == 'user' else 'Assistant'}: "
        f"{_escape_angles(' '.join(m.text.split()))}"
        for m in earlier
    )


def clean_message(message: str) -> str:
    cleaned = message.replace("\r\n", "\n").replace("\r", "\n").strip()
    cleaned = "".join(
        " " if ch.isspace() and ch != "\n" else ch for ch in cleaned if ch not in ZERO_WIDTH
    )
    if not cleaned:
        raise RefineRefused("Write what you want changed.")
    if len(cleaned) > MAX_REFINE_MESSAGE_CHARS:
        raise RefineRefused(f"The message is longer than {MAX_REFINE_MESSAGE_CHARS} characters.")
    if not all(char.isprintable() or char in "\n\t" for char in cleaned):
        raise RefineRefused("The message has a character that cannot be shown.")
    return cleaned


def _scope_label(kind: ScopeKind, ids: list[str] | None, scope: list[str]) -> str:
    noun = "rows, roles and rules" if kind == "roles" else "questions"
    return f"All {noun}" if ids is None else ", ".join(scope[:8]) + ("…" if len(scope) > 8 else "")


@dataclass
class _Work:
    rendered: RenderedPrompt | None = None
    reply: RolesRefineReply | QuestionsRefineReply | None = None
    failed_asks: list[asks.FailedAsk] = field(default_factory=list)
    scope: list[str] = field(default_factory=list)


class FindingsRefineService:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        library: PromptLibrary,
        findings: FindingsService,
        *,
        ensure_editable: Callable[[str], None],
        capabilities: Mapping[str, Capability] | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self._repository = repository
        self._runs = runs
        self._library = library
        self._findings = findings
        self._ensure_editable = ensure_editable
        self._capabilities = CAPABILITIES if capabilities is None else capabilities
        self._clock = clock
        self._chats = {
            "roles": FindingsChatStore(repository, "roles"),
            "questions": FindingsChatStore(repository, "questions"),
        }

    # --- snapshots ------------------------------------------------------------------------------

    def _roles(self, initiative_id: str, profile_text: str | None = None) -> RolesSnapshot:
        snapshot = self._findings.refine_roles_snapshot(initiative_id)
        if profile_text is None:
            return snapshot
        return replace(snapshot, profile_types=profile_rule_types(profile_text))

    def _questions(self, initiative_id: str) -> QuestionsSnapshot:
        return self._findings.refine_questions_snapshot(initiative_id)

    def _scope_ids(self, kind: ScopeKind, initiative_id: str) -> list[str]:
        if kind == "roles":
            snapshot = self._roles(initiative_id)
            return [
                *(row.id for row in snapshot.rows),
                *(role.id for role in snapshot.roles),
                *(rule.id for rule in snapshot.rules),
            ]
        return [unit.id for unit in self._questions(initiative_id).questions]

    # --- asking ---------------------------------------------------------------------------------

    def _refuse_if_busy(self, initiative_id: str, kind: ScopeKind, *, applying: bool) -> None:
        for run in self._runs.list_runs(initiative_id).runs:
            if run.status not in ACTIVE_STATUSES:
                continue
            if run.pipeline == PIPELINES[kind]:
                raise RefineConflict(APPLY_WAITS if applying else REFUSED_ASKING)
            if run.pipeline in PIPELINES.values():
                continue  # the other conversation's request does not touch this one's units
            raise RefineConflict(REFUSED_BUSY)

    def start(self, kind: ScopeKind, initiative_id: str, body: RefineBody) -> RunRecord:
        """Store the message and start the P-12 run. Raises RefineRefused (a blank or too long
        message, a scope that is not here), RefineConflict (a request is being answered, an analysis
        is running), RunRefused or RunConflict, or a RepositoryError. Nothing is stored then."""
        cleaned = clean_message(body.message)
        scope = StoredScope(kind=kind, ids=body.ids)
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            self._refuse_if_busy(initiative_id, kind, applying=False)
            known = self._scope_ids(kind, initiative_id)
            if not known:
                raise RefineRefused(NOTHING_TO_ASK)
            ids = None if body.ids == "all" else list(body.ids)
            if ids is not None and (not ids or any(i not in known for i in ids)):
                raise RefineRefused(
                    "Part of what you chose is not here any more." + NOTHING_CHANGED
                )
            chats = self._chats[kind]
            outcome: list[tuple[str, bool]] = []

            def add(chat: ChatRecord) -> ChatRecord:
                last = chat.messages[-1] if chat.messages else None
                if (
                    last is not None
                    and last.role == "user"
                    and last.text == cleaned
                    and last.scope == scope
                ):
                    outcome.append((last.id, False))
                    return chat
                message = ChatMessage(
                    id=chat.next_message_id(),
                    role="user",
                    text=cleaned,
                    at=self._clock(),
                    scope=scope,
                )
                outcome.append((message.id, True))
                return chat.with_message(message)

            chats.update(initiative_id, add)
            message_id, stored_now = outcome[0]
            pipeline = self._pipeline(kind, initiative_id, cleaned, message_id, scope, ids)
            try:
                return self._runs.start(initiative_id, pipeline)
            except Exception:
                if stored_now:
                    chats.update(initiative_id, lambda chat: chat.without_message(message_id))
                raise

    def _pipeline(
        self,
        kind: ScopeKind,
        initiative_id: str,
        user_message: str,
        user_message_id: str,
        scope: StoredScope,
        ids: list[str] | None,
    ) -> PipelineDef:
        work = _Work()
        prompt_id = PROMPTS[kind]
        chats = self._chats[kind]

        def collecting(ctx: RunContext) -> None:
            chat = chats.read(initiative_id)
            if kind == "roles":
                context, in_scope = roles_context(self._roles(initiative_id), ids)
            else:
                context, in_scope = questions_context(self._questions(initiative_id), ids)
            if not in_scope:
                raise RunFailed(
                    "scope_gone",
                    "None of what this request is about is here any more. Nothing was asked.",
                )
            work.scope = in_scope
            work.rendered = ctx.render(
                prompt_id,
                {
                    "scope_label": _escape_angles(_scope_label(kind, ids, in_scope)),
                    "scope_ids": json_input(list(in_scope)),
                    "context_json": context,
                    "recent_messages": history_lines(chat, user_message_id),
                    "user_message": user_message,
                },
            )

        def check_reply(reply: ParsedReply) -> RolesRefineReply | QuestionsRefineReply:
            if kind == "roles":
                return asks.parsed(RolesRefineReply, reply)
            return asks.parsed(QuestionsRefineReply, reply)

        def asking(ctx: RunContext) -> None:
            assert work.rendered is not None
            try:
                _, work.reply = asks.ask(
                    ctx,
                    work.rendered,
                    max_tokens=MAX_TOKENS,
                    unit="refine",
                    check=check_reply,
                    failed=work.failed_asks,
                )
            except asks.AskFailed as error:
                raise asks.run_failure(prompt_id, error) from None

        def checking(ctx: RunContext) -> None:
            assert work.rendered is not None and work.reply is not None
            self._check_and_store(ctx, kind, initiative_id, work)

        stages: tuple[tuple[str, Callable[[RunContext], None]], ...] = (
            (STAGE_COLLECTING, collecting),
            (STAGE_ASKING, asking),
            (STAGE_CHECKING, checking),
        )
        return PipelineDef(PIPELINES[kind], tuple(StageDef(n, run) for n, run in stages))

    def _check_and_store(
        self, ctx: RunContext, kind: ScopeKind, initiative_id: str, work: _Work
    ) -> None:
        rendered, reply = work.rendered, work.reply
        assert rendered is not None and reply is not None
        chats = self._chats[kind]
        forbidden = rendered.forbidden_terms or DEFAULT_FORBIDDEN_TERMS
        first = chats.read(initiative_id).next_proposal_number()
        run = VerifierRun()
        at = self._clock()
        ids: list[str] = []
        offered: list[StoredProposal] = []
        findings: list[Finding] = []
        roles = self._roles(initiative_id, rendered.profile.text) if kind == "roles" else None
        questions = self._questions(initiative_id) if kind == "questions" else None
        for position in range(len(reply.proposals)):
            proposal_id = f"p-{first + position}"
            ids.append(proposal_id)
            checked: Checked
            if roles is not None and isinstance(reply, RolesRefineReply):
                checked = check_roles(
                    roles,
                    reply.proposals[position],
                    proposal_id,
                    work.scope,
                    forbidden=forbidden,
                    run=run,
                    at=at,
                    clock=self._clock,
                )
            else:
                assert questions is not None and isinstance(reply, QuestionsRefineReply)
                checked = check_questions(
                    questions,
                    reply.proposals[position],
                    proposal_id,
                    work.scope,
                    forbidden=forbidden,
                    run=run,
                    at=at,
                    clock=self._clock,
                )
            findings.extend(checked.findings)
            if checked.proposal is not None:
                title, detail = (
                    describe_roles(roles, checked.proposal)
                    if roles is not None
                    else describe_questions(questions, checked.proposal)  # type: ignore[arg-type]
                )
                offered.append(
                    checked.proposal.model_copy(update={"title": title, "detail": detail})
                )
        if not ids:
            self._ran_over_nothing(kind, run)
        question = (reply.needs_clarification or "").strip() or None
        findings.extend(
            reply_text_findings(
                {
                    "message": reply.message,
                    **({"needs_clarification": question} if question else {}),
                },
                forbidden,
                run,
            )
        )
        verified = set(ctx.account(rendered, ids, findings, ran=run.names))
        kept = [p for p in offered if p.id in verified]
        lines = [
            not_offered_line(_reasons(findings, proposal_id))
            for proposal_id in ids
            if proposal_id not in verified
        ]
        wording_failed = any(f.unit_ref in ("message", "needs_clarification") for f in findings)
        if wording_failed:
            question = None
        all_refused = bool(ids) and not kept
        if all_refused:
            shown = None if wording_failed else question
        else:
            shown = WORDING_FAILED if wording_failed else question or reply.message
        text = "\n\n".join([part for part in (shown, *lines) if part])
        result: dict[str, JsonValue] = {
            "offered": [{"id": p.id, "op": p.op, "title": p.title} for p in kept],
            "not_offered": len(ids) - len(kept),
            "failed_asks": [
                {"call": a.call, "rule": a.rule, "detail": a.detail} for a in work.failed_asks
            ],
            "parameters": {
                "scope_ids": list(work.scope),
                "prompt": f"{rendered.prompt_id} v{rendered.version}",
            },
        }
        ctx.keep_result(result, units=len(kept))

        def add_reply(chat: ChatRecord) -> ChatRecord:
            return chat.with_message(
                ChatMessage(
                    id=chat.next_message_id(),
                    role="assistant",
                    text=text,
                    at=self._clock(),
                    proposals=kept,
                    clarification=question,
                    run_id=ctx.run_id,
                    prompt_id=rendered.prompt_id,
                    prompt_version=rendered.version,
                )
            )

        chats.update(initiative_id, add_reply)

    @staticmethod
    def _ran_over_nothing(kind: ScopeKind, run: VerifierRun) -> None:
        """A reply with no proposal: the verifiers the prompt names ran over nothing, and the run
        says so."""
        from ai.verifiers import id_resolves, targets_within_scope
        from ai.verifiers.discover_refine import evidence_unit_exists_if_present
        from ai.verifiers.discover_roles import (
            a_trigger_allowed,
            c_and_i_are_inferred,
            duplicate_check,
            inferred_has_verb,
            role_in_list,
            trigger_words_in_unit,
            type_in_profile_list,
            unit_ids_exist,
        )

        if kind == "roles":
            run.run_over_nothing(
                targets_within_scope,
                id_resolves,
                role_in_list,
                a_trigger_allowed,
                c_and_i_are_inferred,
                inferred_has_verb,
                type_in_profile_list,
                trigger_words_in_unit,
                evidence_unit_exists_if_present,
            )
        else:
            run.run_over_nothing(targets_within_scope, id_resolves, unit_ids_exist, duplicate_check)

    # --- reading --------------------------------------------------------------------------------

    def _prompt_version(self, kind: ScopeKind) -> int | None:
        try:
            return self._library.active_version(PROMPTS[kind])
        except PromptError:
            return None

    def _cannot_apply(self, kind: ScopeKind, initiative_id: str) -> str | None:
        try:
            self._ensure_editable(initiative_id)
            self._refuse_if_busy(initiative_id, kind, applying=True)
        except DiscoverError as error:
            return str(error)
        return None

    def _kind_state(self, initiative_id: str, kind: str) -> tuple[list[Unit], list[str] | None]:
        units = self._repository.list_units(initiative_id, kind)
        if kind != gaps_read.KIND_CLARIFICATION:
            return units, None
        return units, list(self._questions(initiative_id).order)

    def state(self, kind: ScopeKind, initiative_id: str) -> FindingsRefineState:
        self._repository.get_initiative(initiative_id)
        chat = self._chats[kind].read(initiative_id)
        reason = self._cannot_apply(kind, initiative_id)
        cache: dict[str, tuple[list[Unit], list[str] | None]] = {}

        def current(unit_kind: str) -> tuple[list[Unit], list[str] | None]:
            if unit_kind not in cache:
                cache[unit_kind] = self._kind_state(initiative_id, unit_kind)
            return cache[unit_kind]

        def can_undo(proposal: StoredProposal) -> bool:
            applied = proposal.applied
            if proposal.status != "applied" or applied is None or reason is not None:
                return False
            units, order = current(applied.kind)
            return kind_fingerprint(units, order if applied.before_order is not None else None) == (
                applied.fingerprint_after
            )

        messages = [
            MessageView(
                id=message.id,
                role=message.role,
                text=message.text,
                at=message.at,
                scope=message.scope,
                clarification=message.clarification,
                proposals=[
                    ProposalView(
                        id=p.id,
                        op=p.op,
                        title=p.title,
                        detail=p.detail,
                        reason=p.reason,
                        status=p.status,
                        can_undo=can_undo(p),
                    )
                    for p in message.proposals
                ],
            )
            for message in chat.messages
        ]
        version = self._prompt_version(kind)
        pending, failed = self._progress(kind, initiative_id, chat)
        return FindingsRefineState(
            kind=kind,
            messages=messages,
            pills=self._capabilities[kind].visible(version),
            pending=pending,
            failed=failed,
            can_apply=reason is None,
            cannot_apply_reason=reason,
            prompt_version=version,
        )

    def _progress(
        self, kind: ScopeKind, initiative_id: str, chat: ChatRecord
    ) -> tuple[Pending | None, Failed | None]:
        runs = [
            r for r in self._runs.list_runs(initiative_id).runs if r.pipeline == PIPELINES[kind]
        ]
        if not runs:
            return None, None
        latest = runs[-1]
        if latest.status in ("running", "cancelling"):
            stage = next((s.name for s in latest.stages if s.status == "in_progress"), None)
            status: Literal["running", "cancelling"] = (
                "cancelling" if latest.status == "cancelling" else "running"
            )
            return Pending(run_id=latest.run_id, status=status, stage=stage), None
        unanswered = bool(chat.messages) and chat.messages[-1].role == "user"
        if not unanswered or latest.status not in ("failed", "cancelled", "partial"):
            return None, None
        if latest.error is not None:
            return None, Failed(
                run_id=latest.run_id,
                message=latest.error.message,
                kept=latest.error.kept,
                retryable=latest.error.retryable,
            )
        return None, Failed(
            run_id=latest.run_id,
            message="The request was cancelled. Nothing was offered.",
            kept="Nothing was changed.",
            retryable=True,
        )

    # --- Apply, Discard, Undo -------------------------------------------------------------------

    def _proposal(
        self, kind: ScopeKind, initiative_id: str, proposal_id: str
    ) -> tuple[StoredProposal, ChatMessage]:
        found = self._chats[kind].read(initiative_id).find_proposal(proposal_id)
        if found is None:
            raise NoSuchProposal
        return found

    def _words(
        self, kind: ScopeKind, initiative_id: str, proposal: StoredProposal
    ) -> tuple[str, str]:
        if kind == "roles":
            return describe_roles(self._roles(initiative_id), proposal)
        return describe_questions(self._questions(initiative_id), proposal)

    def _write(self, initiative_id: str, kind: str, plan: Plan) -> None:
        self._repository.replace_units(initiative_id, kind, list(plan.after))
        if plan.order_after is not None:
            order: list[JsonValue] = [*plan.order_after]
            self._repository.write_records(initiative_id, ORDER_RECORD, {"order": order})

    def _restore(
        self, initiative_id: str, kind: str, before: list[Unit], order: list[str] | None
    ) -> None:
        self._repository.replace_units(initiative_id, kind, before)
        if order is not None:
            listed: list[JsonValue] = [*order]
            self._repository.write_records(initiative_id, ORDER_RECORD, {"order": listed})

    def apply(self, kind: ScopeKind, initiative_id: str, proposal_id: str) -> FindingsRefineState:
        """Apply a pending proposal, checked again against what is stored now."""
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            self._ensure_editable(initiative_id)
            self._refuse_if_busy(initiative_id, kind, applying=True)
            proposal, _ = self._proposal(kind, initiative_id, proposal_id)
            if proposal.status != "pending":
                raise _settled(proposal.status)
            at = self._clock()
            try:
                if kind == "roles":
                    roles = self._roles(initiative_id)
                    if offer_fingerprint_roles(roles, proposal) != proposal.fingerprint:
                        raise RefineConflict(MOVED_ON)
                    plan = plan_roles(roles, proposal, at=at, clock=self._clock)
                    title, detail = describe_roles(roles, proposal)
                else:
                    questions = self._questions(initiative_id)
                    if offer_fingerprint_questions(questions, proposal) != proposal.fingerprint:
                        raise RefineConflict(MOVED_ON)
                    plan = plan_questions(questions, proposal, at=at, clock=self._clock)
                    title, detail = describe_questions(questions, proposal)
            except (EditRefused, EditConflict) as error:
                raise RefineConflict(str(error) or NO_LONGER_FITS) from None
            unit_kind = plan.kind
            order_before = None if plan.order_before is None else list(plan.order_before)
            applied = Applied(
                kind=unit_kind,
                before_units=[u.to_json() for u in plan.before],
                before_order=order_before,
                created_ids=list(plan.created_ids),
                fingerprint_after=kind_fingerprint(plan.after, plan.order_after),
                at=at,
            )
            before = list(plan.before)
            raw_order = self._questions(initiative_id).order if order_before is not None else None
            try:
                self._write(initiative_id, unit_kind, plan)
                self._chats[kind].update(
                    initiative_id,
                    lambda chat: chat.with_proposal(
                        proposal_id, status="applied", applied=applied, title=title, detail=detail
                    ),
                )
            except Exception:
                try:
                    self._restore(
                        initiative_id,
                        unit_kind,
                        before,
                        None if raw_order is None else list(raw_order),
                    )
                except Exception as restore_error:  # noqa: BLE001 - logged; the first error stays
                    logger.error(
                        "A change could not be taken back (%s). The units may hold a change the "
                        "conversation does not record.",
                        type(restore_error).__name__,
                    )
                raise
            return self.state(kind, initiative_id)

    def discard(self, kind: ScopeKind, initiative_id: str, proposal_id: str) -> FindingsRefineState:
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            proposal, _ = self._proposal(kind, initiative_id, proposal_id)
            if proposal.status != "pending":
                raise _settled(proposal.status)
            title, detail = self._words(kind, initiative_id, proposal)
            self._chats[kind].update(
                initiative_id,
                lambda chat: chat.with_proposal(
                    proposal_id, status="discarded", title=title, detail=detail
                ),
            )
            return self.state(kind, initiative_id)

    def undo(self, kind: ScopeKind, initiative_id: str, proposal_id: str) -> FindingsRefineState:
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            self._ensure_editable(initiative_id)
            self._refuse_if_busy(initiative_id, kind, applying=True)
            proposal, _ = self._proposal(kind, initiative_id, proposal_id)
            applied = proposal.applied
            if proposal.status != "applied" or applied is None:
                raise RefineConflict(NOT_APPLIED)
            units, order = self._kind_state(initiative_id, applied.kind)
            now = kind_fingerprint(units, order if applied.before_order is not None else None)
            if now != applied.fingerprint_after:
                raise RefineConflict(NOT_AS_LEFT)
            before = [Unit.from_json(data) for data in applied.before_units]
            self._restore(initiative_id, applied.kind, before, applied.before_order)
            try:
                self._chats[kind].update(
                    initiative_id, lambda chat: chat.with_proposal(proposal_id, status="undone")
                )
            except Exception:
                self._restore(initiative_id, applied.kind, units, order)
                raise
            return self.state(kind, initiative_id)


def _settled(status: str) -> RefineConflict:
    said = {"applied": "applied", "discarded": "discarded", "undone": "undone"}.get(status, status)
    return RefineConflict(f"This proposal has already been {said}." + NOTHING_CHANGED)


__all__ = [
    "CAPABILITIES",
    "PIPELINES",
    "PROMPTS",
    "Capability",
    "FindingsRefineService",
    "clean_message",
    "history_lines",
]
