"""Refine with AI on the Fit-Gap and Requirements screen: ask, read, Apply, Discard, Undo (M7c;
spec 06
5.3; spec 02 AIS-18, AIS-19; prompt p12.refine_fitgap). It follows
`discover.findings_refine_service`
and shares its wording rules.

The model PROPOSES (a P-12 run stores its verified proposals in the conversation), the scripts
VERIFY
(`design.refine_ops.check`), a person APPLIES. Nothing changes the stored lines until Apply, and
Apply is refused while a version is confirmed and frozen: asking is allowed on a frozen version,
applying is not.

Output labels: the proposals are an Augmented LLM workflow (scoped retrieval, schema-bound proposal,
verifier, human Apply); applying one is Deterministic (the same edit code the Details panel uses),
and
a recheck is a new run of the classification (Augmented LLM workflow), not an edit.

Rules, each tested:
- One active refine run per initiative; a fit-gap run that is going blocks asking, Apply and Undo.
- One press acts once: a proposal that is applied, discarded or undone is refused a second time.
- An Apply is refused, in plain words, if what the proposal touches has changed since it was offered
  or no longer passes the checks. An Undo is refused unless the units are exactly as the Apply left
  them. A recheck is not undone.
- If the conversation cannot be written after the units were, the units are put back.
- A proposal the scripts reject is never offered: the message says so, in rules and ids and never in
  the model's words, and the run record lists each.
"""

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Final, Literal

from pydantic import JsonValue

from ai.prompt_loader import PromptError, PromptLibrary, RenderedPrompt, json_input
from ai.runs import PipelineDef, RunContext, RunFailed, RunRecord, RunService, StageDef
from ai.runs.context import ParsedReply
from ai.runs.models import ACTIVE_STATUSES
from ai.verifiers import DEFAULT_FORBIDDEN_TERMS, Finding
from ai.verifiers.ran import VerifierRun
from design import lines
from design.documents import load_target_set
from design.models import PIPELINE_FITGAP, target_label
from design.refine_ops import (
    MOVED_ON,
    NO_LONGER_FITS,
    NOT_AS_LEFT,
    Checked,
    RefineReply,
    Snapshot,
    check,
    context,
    describe,
    offer_fingerprint,
    plan,
    ran_over_nothing,
    state_fingerprint,
)
from design.refine_store import (
    Applied,
    ChatMessage,
    ChatRecord,
    Failed,
    FitGapChatStore,
    FitGapRefineState,
    MessageView,
    Pending,
    ProposalView,
    RefineBody,
    StoredProposal,
    StoredScope,
)
from design.store import DesignStore
from discover import asks
from discover.edit_errors import EditConflict, EditRefused
from discover.errors import DiscoverError
from discover.locks import initiative_lock
from discover.refine_errors import NOTHING_CHANGED, NoSuchProposal, RefineConflict, RefineRefused
from discover.refine_pipeline import WORDING_FAILED, _reasons, not_offered_line, reply_text_findings
from frame.refine_pipeline import STAGE_ASKING, STAGE_CHECKING, STAGE_COLLECTING
from frame.service import MAX_REFINE_MESSAGE_CHARS, ZERO_WIDTH
from repository.clock import Clock, utc_now
from repository.interface import Repository
from repository.models import Unit

logger = logging.getLogger(__name__)

#: The flag of M7c (amendment rule 4). With it false the Refine routes are not registered, the
#: screen is told so (`refine_enabled`) and no dock is drawn. One line flips it.
ENABLED: Final = True
PROMPT_ID: Final = "p12.refine_fitgap"
PIPELINE_ID: Final = "P-12-fitgap"
MAX_TOKENS: Final = 4000
RECENT_MESSAGES: Final = 6
NO_EARLIER_MESSAGES: Final = "(no earlier messages)"

REFUSED_ASKING: Final = (
    "A request is already being answered. Wait for it to end, or cancel it." + NOTHING_CHANGED
)
REFUSED_BUSY: Final = (
    "A fit-gap run is going, so this cannot be asked about or changed now." + NOTHING_CHANGED
)
APPLY_WAITS: Final = (
    "A request is still being answered. Wait for it to end, then apply." + NOTHING_CHANGED
)
NOT_APPLIED: Final = (
    "This proposal has not been applied, so there is nothing to undo." + NOTHING_CHANGED
)
RECHECK_NOT_UNDONE: Final = (
    "A recheck made a new classification of the line. It is not undone: change the line with "
    "Save Changes if you want it different." + NOTHING_CHANGED
)
CANNOT_WRITE_CHAT: Final = (
    "The conversation could not be saved, so the change was taken back." + NOTHING_CHANGED
)
NOTHING_TO_ASK: Final = "There is no requirement to ask about yet." + NOTHING_CHANGED
EDITED_LINE: Final = (
    "A line you edited is not classified again by a recheck. Change it with Save Changes."
)

#: What each prompt version can pass, and the suggested requests that rely on it. Data, not logic:
#: a version with no row has no pills (fail closed).
CAPABILITY: Final[Mapping[int, frozenset[str]]] = {
    1: frozenset(
        {
            "change_disposition",
            "change_gap_type",
            "request_recheck",
            "reword_requirement",
            "set_must_have",
            "add_question",
            "add_comment",
        }
    )
}
PILLS: Final = (
    ("Check the Unsupported lines for a quote", frozenset({"change_disposition"})),
    ("Look again at the Not Evidenced lines", frozenset({"request_recheck", "add_question"})),
    ("Check the Must-Have values", frozenset({"set_must_have", "add_comment"})),
)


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


@dataclass
class _Work:
    rendered: RenderedPrompt | None = None
    reply: RefineReply | None = None
    failed_asks: list[asks.FailedAsk] = field(default_factory=list)
    scope: list[str] = field(default_factory=list)


class DesignRefine:
    def __init__(
        self,
        repository: Repository,
        runs: RunService,
        library: PromptLibrary,
        *,
        ensure_not_frozen: Callable[[str], None],
        start_recheck: Callable[[str, str, str], RunRecord],
        clock: Clock = utc_now,
    ) -> None:
        self._repository = repository
        self._runs = runs
        self._library = library
        self._ensure_not_frozen = ensure_not_frozen
        self._start_recheck = start_recheck
        self._clock = clock
        self._chat = FitGapChatStore(repository)
        self._store = DesignStore(repository)

    # --- the snapshot -------------------------------------------------------------------------

    def snapshot(self, initiative_id: str) -> Snapshot:
        record = self._repository.get_initiative(initiative_id)
        target = load_target_set(self._repository, record)
        profile = self._store.read_target(initiative_id).profile
        return Snapshot(
            requirements=self._store.requirements(initiative_id),
            target_units=target.units,
            rules={u.id: u for u in self._repository.list_units(initiative_id, "rule")},
            questions=self._store.questions(initiative_id),
            role_names={u.id: u.label for u in self._repository.list_units(initiative_id, "role")},
            target_words=()
            if profile is None
            else tuple(w for w in (profile.vendor, profile.product) if w.strip()),
        )

    def _scope_ids(self, initiative_id: str) -> list[str]:
        return [lines.fg_id(u.id) for u in lines.live(self._store.requirements(initiative_id))]

    # --- asking -------------------------------------------------------------------------------

    def _refuse_if_busy(self, initiative_id: str, *, applying: bool) -> None:
        for run in self._runs.list_runs(initiative_id).runs:
            if run.status not in ACTIVE_STATUSES:
                continue
            if run.pipeline == PIPELINE_ID:
                raise RefineConflict(APPLY_WAITS if applying else REFUSED_ASKING)
            raise RefineConflict(REFUSED_BUSY)

    def start(self, initiative_id: str, body: RefineBody) -> RunRecord:
        """Store the message and start the P-12 run. Raises RefineRefused, RefineConflict,
        RunRefused
        or RunConflict, or a RepositoryError. Nothing is stored then."""
        cleaned = clean_message(body.message)
        scope = StoredScope(ids=body.ids)
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            self._refuse_if_busy(initiative_id, applying=False)
            known = self._scope_ids(initiative_id)
            if not known:
                raise RefineRefused(NOTHING_TO_ASK)
            ids = None if body.ids == "all" else list(body.ids)
            if ids is not None and (not ids or any(i not in known for i in ids)):
                raise RefineRefused(
                    "Part of what you chose is not here any more." + NOTHING_CHANGED
                )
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

            self._chat.update(initiative_id, add)
            message_id, stored_now = outcome[0]
            pipeline = self._pipeline(initiative_id, cleaned, message_id, ids)
            try:
                return self._runs.start(initiative_id, pipeline)
            except Exception:
                if stored_now:
                    self._chat.update(initiative_id, lambda chat: chat.without_message(message_id))
                raise

    def _pipeline(
        self, initiative_id: str, user_message: str, user_message_id: str, ids: list[str] | None
    ) -> PipelineDef:
        work = _Work()

        def collecting(ctx: RunContext) -> None:
            chat = self._chat.read(initiative_id)
            text, in_scope = context(self.snapshot(initiative_id), ids)
            if not in_scope:
                raise RunFailed(
                    "scope_gone",
                    "None of what this request is about is here any more. Nothing was asked.",
                )
            work.scope = in_scope
            label = (
                "All lines"
                if ids is None
                else ", ".join(in_scope[:8]) + ("…" if len(in_scope) > 8 else "")
            )
            work.rendered = ctx.render(
                PROMPT_ID,
                {
                    "scope_label": _escape_angles(label),
                    "scope_ids": json_input(list(in_scope)),
                    "context_json": text,
                    "recent_messages": history_lines(chat, user_message_id),
                    "user_message": user_message,
                },
            )

        def check_reply(reply: ParsedReply) -> RefineReply:
            return asks.parsed(RefineReply, reply)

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
                raise asks.run_failure(PROMPT_ID, error) from None

        def checking(ctx: RunContext) -> None:
            assert work.rendered is not None and work.reply is not None
            self._check_and_store(ctx, initiative_id, work)

        stages: tuple[tuple[str, Callable[[RunContext], None]], ...] = (
            (STAGE_COLLECTING, collecting),
            (STAGE_ASKING, asking),
            (STAGE_CHECKING, checking),
        )
        return PipelineDef(PIPELINE_ID, tuple(StageDef(n, run) for n, run in stages))

    def _check_and_store(self, ctx: RunContext, initiative_id: str, work: _Work) -> None:
        rendered, reply = work.rendered, work.reply
        assert rendered is not None and reply is not None
        forbidden = rendered.forbidden_terms or DEFAULT_FORBIDDEN_TERMS
        first = self._chat.read(initiative_id).next_proposal_number()
        run = VerifierRun()
        at = self._clock()
        snapshot = self.snapshot(initiative_id)
        ids: list[str] = []
        offered: list[StoredProposal] = []
        findings: list[Finding] = []
        for position, item in enumerate(reply.proposals):
            proposal_id = f"p-{first + position}"
            ids.append(proposal_id)
            checked: Checked = check(
                snapshot,
                item,
                proposal_id,
                work.scope,
                forbidden=forbidden,
                run=run,
                at=at,
                clock=self._clock,
            )
            if checked.proposal is not None and checked.proposal.op == "request_recheck":
                unit = snapshot.by_id.get(checked.proposal.touched_ids[0])
                if (
                    unit is not None
                    and lines.extra(unit).get("edited") is True
                    and lines.disposition_of(unit)
                ):
                    checked = Checked(
                        None,
                        [
                            *checked.findings,
                            Finding("schema_valid", EDITED_LINE_REASON, proposal_id),
                        ],
                    )
            findings.extend(checked.findings)
            if checked.proposal is not None:
                title, detail = describe(snapshot, checked.proposal)
                offered.append(
                    checked.proposal.model_copy(update={"title": title, "detail": detail})
                )
        if not ids:
            ran_over_nothing(run)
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
        not_offered = [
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
        text = "\n\n".join([part for part in (shown, *not_offered) if part])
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

        self._chat.update(initiative_id, add_reply)

    # --- reading ------------------------------------------------------------------------------

    def _prompt_version(self) -> int | None:
        try:
            return self._library.active_version(PROMPT_ID)
        except PromptError:
            return None

    def _cannot_apply(self, initiative_id: str) -> str | None:
        try:
            self._ensure_not_frozen(initiative_id)
            self._refuse_if_busy(initiative_id, applying=True)
        except DiscoverError as error:
            return str(error)
        return None

    def state(self, initiative_id: str) -> FitGapRefineState:
        self._repository.get_initiative(initiative_id)
        chat = self._chat.read(initiative_id)
        reason = self._cannot_apply(initiative_id)
        requirements = self._store.requirements(initiative_id)
        questions = self._store.questions(initiative_id)

        def can_undo(proposal: StoredProposal) -> bool:
            applied = proposal.applied
            if proposal.status != "applied" or applied is None or reason is not None:
                return False
            if proposal.op == "request_recheck":
                return False
            touched_questions = applied.kind == "fitgap_question" or applied.created_ids != []
            return (
                state_fingerprint(requirements, questions if touched_questions else None)
                == applied.fingerprint_after
            ) or (state_fingerprint(requirements, questions) == applied.fingerprint_after)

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
        version = self._prompt_version()
        can = CAPABILITY.get(version) if version is not None else None
        pending, failed = self._progress(initiative_id, chat)
        return FitGapRefineState(
            messages=messages,
            pills=[] if can is None else [label for label, relies in PILLS if relies <= can],
            pending=pending,
            failed=failed,
            can_apply=reason is None,
            cannot_apply_reason=reason,
            prompt_version=version,
            scope_ids=self._scope_ids(initiative_id),
        )

    def _progress(
        self, initiative_id: str, chat: ChatRecord
    ) -> tuple[Pending | None, Failed | None]:
        runs = [r for r in self._runs.list_runs(initiative_id).runs if r.pipeline == PIPELINE_ID]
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

    # --- Apply, Discard, Undo -----------------------------------------------------------------

    def _proposal(self, initiative_id: str, proposal_id: str) -> StoredProposal:
        found = self._chat.read(initiative_id).find_proposal(proposal_id)
        if found is None:
            raise NoSuchProposal
        return found[0]

    def _write(self, initiative_id: str, after: list[Unit], questions: list[Unit] | None) -> None:
        self._store.replace_requirements(initiative_id, after)
        if questions is not None:
            self._store.replace_questions(initiative_id, questions)

    def apply(self, initiative_id: str, proposal_id: str) -> FitGapRefineState:
        """Apply a pending proposal, checked again against what is stored now."""
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            self._ensure_not_frozen(initiative_id)
            self._refuse_if_busy(initiative_id, applying=True)
            proposal = self._proposal(initiative_id, proposal_id)
            if proposal.status != "pending":
                raise _settled(proposal.status)
            snapshot = self.snapshot(initiative_id)
            if offer_fingerprint(snapshot, proposal) != proposal.fingerprint:
                raise RefineConflict(MOVED_ON)
            at = self._clock()
            title, detail = describe(snapshot, proposal)
            if proposal.op == "request_recheck":
                return self._apply_recheck(initiative_id, proposal, snapshot, title, detail, at)
            try:
                made = plan(snapshot, proposal, at=at, clock=self._clock)
            except (EditRefused, EditConflict) as error:
                raise RefineConflict(str(error) or NO_LONGER_FITS) from None
            touches_questions = made.questions_after is not None
            applied = Applied(
                kind="fitgap_question" if proposal.op == "add_question" else "requirement",
                before_units=[
                    u.to_json()
                    for u in (
                        made.requirements_before
                        if proposal.op != "add_question"
                        else made.questions_before or []
                    )
                ],
                created_ids=list(made.created_ids),
                fingerprint_after=state_fingerprint(
                    made.requirements_after,
                    list(made.questions_after)
                    if touches_questions and made.questions_after is not None
                    else None,
                ),
                at=at,
            )
            before_questions = (
                list(made.questions_before) if made.questions_before is not None else None
            )
            try:
                self._write(
                    initiative_id,
                    list(made.requirements_after),
                    None if made.questions_after is None else list(made.questions_after),
                )
                self._chat.update(
                    initiative_id,
                    lambda chat: chat.with_proposal(
                        proposal_id, status="applied", applied=applied, title=title, detail=detail
                    ),
                )
            except Exception:
                try:
                    self._write(initiative_id, list(made.requirements_before), before_questions)
                except Exception as restore_error:  # noqa: BLE001 - logged; the first error stays
                    logger.error(
                        "A change could not be taken back (%s). The lines may hold a change the "
                        "conversation does not record.",
                        type(restore_error).__name__,
                    )
                raise
            return self.state(initiative_id)

    def _apply_recheck(
        self,
        initiative_id: str,
        proposal: StoredProposal,
        snapshot: Snapshot,
        title: str,
        detail: str,
        at: str,
    ) -> FitGapRefineState:
        hint = str(proposal.fields.get("recheck_hint") or "")
        req_id = proposal.touched_ids[0]
        applied = Applied(
            kind="requirement", before_units=[], created_ids=[], fingerprint_after="recheck", at=at
        )
        self._start_recheck(initiative_id, req_id, hint)
        self._chat.update(
            initiative_id,
            lambda chat: chat.with_proposal(
                proposal.id, status="applied", applied=applied, title=title, detail=detail
            ),
        )
        return self.state(initiative_id)

    def discard(self, initiative_id: str, proposal_id: str) -> FitGapRefineState:
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            proposal = self._proposal(initiative_id, proposal_id)
            if proposal.status != "pending":
                raise _settled(proposal.status)
            title, detail = describe(self.snapshot(initiative_id), proposal)
            self._chat.update(
                initiative_id,
                lambda chat: chat.with_proposal(
                    proposal_id, status="discarded", title=title, detail=detail
                ),
            )
            return self.state(initiative_id)

    def undo(self, initiative_id: str, proposal_id: str) -> FitGapRefineState:
        with initiative_lock(initiative_id):
            self._repository.get_initiative(initiative_id)
            self._ensure_not_frozen(initiative_id)
            self._refuse_if_busy(initiative_id, applying=True)
            proposal = self._proposal(initiative_id, proposal_id)
            applied = proposal.applied
            if proposal.status != "applied" or applied is None:
                raise RefineConflict(NOT_APPLIED)
            if proposal.op == "request_recheck":
                raise RefineConflict(RECHECK_NOT_UNDONE)
            requirements = self._store.requirements(initiative_id)
            questions = self._store.questions(initiative_id)
            now_state = (
                state_fingerprint(requirements, questions),
                state_fingerprint(requirements, None),
            )
            if applied.fingerprint_after not in now_state:
                raise RefineConflict(NOT_AS_LEFT)
            before = [Unit.from_json(data) for data in applied.before_units]
            if applied.kind == "fitgap_question":
                self._store.replace_questions(initiative_id, before)
            else:
                self._store.replace_requirements(initiative_id, before)
                if proposal.op == "change_disposition":
                    self._restore_questions(initiative_id, before)
            try:
                self._chat.update(
                    initiative_id, lambda chat: chat.with_proposal(proposal_id, status="undone")
                )
            except Exception:
                self._store.replace_requirements(initiative_id, requirements)
                self._store.replace_questions(initiative_id, questions)
                raise
            return self.state(initiative_id)

    def _restore_questions(self, initiative_id: str, requirements: list[Unit]) -> None:
        """After a disposition change is undone, a Not Evidenced line has its question again and a
        line that is not Not Evidenced has none: the questions follow the lines."""
        from design.questions import question_req, with_questions_for

        questions = [
            q
            for q in self._store.questions(initiative_id)
            if any(
                u.id == question_req(q) and lines.disposition_of(u) == "Not Evidenced"
                for u in lines.live(requirements)
            )
        ]
        at = self._clock()
        for unit in lines.live(requirements):
            if lines.disposition_of(unit) == "Not Evidenced":
                text = lines.fit_gap_text(unit, "question_to_ask") or lines.default_question(unit)
                questions = with_questions_for(questions, unit, text, at, "refine")
        self._store.replace_questions(initiative_id, questions)


EDITED_LINE_REASON: Final = EDITED_LINE


def _settled(status: str) -> RefineConflict:
    said = {"applied": "applied", "discarded": "discarded", "undone": "undone"}.get(status, status)
    return RefineConflict(f"This proposal has already been {said}." + NOTHING_CHANGED)


_ = (PIPELINE_FITGAP, target_label)

__all__ = [
    "CAPABILITY",
    "ENABLED",
    "PILLS",
    "PIPELINE_ID",
    "PROMPT_ID",
    "DesignRefine",
    "clean_message",
    "history_lines",
]
