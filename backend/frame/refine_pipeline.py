"""The P-12 pipeline: refine the capability map by talking it through (spec 04 FRM-16; spec 02
AIS-18, AIS-19, section 4.7; the p12.refine_map prompt).

The stages are the real steps the product performs and nothing else (FRM-23): collecting the scope
the model is shown, one model call, checking each proposal. The model PROPOSES; the scripts in
`refine.py` VERIFY; nothing changes the map here. A proposal that passes is stored with the
assistant's message, pending; a proposal that fails is counted, listed on the run, NOT offered, and
the message says that it was not and why, in rules and ids and never in the model's words.

The user's message is stored by the service before the run starts. A run that fails (the API, a
reply that does not parse) stores no assistant message, and the state says the run failed.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Final, Literal

from pydantic import JsonValue, ValidationError

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import PipelineDef, RunContext, RunFailed, StageDef
from ai.runs.context import ParsedReply
from ai.verifiers import DEFAULT_FORBIDDEN_TERMS, Finding
from ai.verifiers.ran import VerifierRun
from frame import refine
from frame.chat import ChatMessage, ChatRecord, ChatStore, StoredNewNode, StoredProposal
from frame.models import CapabilityNode
from frame.store import MapStore
from repository.clock import Clock

PROMPT_ID: Final = "p12.refine_map"
PIPELINE_ID: Final = "P-12"
MAX_TOKENS: Final = 4000

STAGE_COLLECTING: Final = "Collecting the scope"
STAGE_ASKING: Final = "Asking the model"
STAGE_CHECKING: Final = "Checking the proposal"

RECENT_MESSAGES: Final = 6
NO_EARLIER_MESSAGES: Final = "(no earlier messages)"
NOT_OFFERED: Final = "I could not offer that change"
#: Reasons shown for one change that was not offered; the run record holds every one.
REASONS_SHOWN: Final = 2


@dataclass
class _Work:
    """What one stage hands the next. A run is driven by one thread, so this is not shared."""

    rendered: RenderedPrompt | None = None
    reply: ParsedReply | None = None
    value: dict[str, JsonValue] = field(default_factory=dict)


def _escape_angles(text: str) -> str:
    """The same escape as a JSON input (`json_input`): a closing tag cannot be carried into a data
    block through text that was stored from an earlier turn."""
    return text.replace("<", "\\u003c").replace(">", "\\u003e")


def history_lines(chat: ChatRecord, current_id: str) -> str:
    """The last messages before the current one, one line each: "Consultant: ..." or "Assistant:
    ...". A message is one line however it was written, so it cannot pass for another speaker."""
    earlier = [message for message in chat.messages if message.id != current_id]
    shown = earlier[-RECENT_MESSAGES:]
    if not shown:
        return NO_EARLIER_MESSAGES
    return "\n".join(
        f"{'Consultant' if message.role == 'user' else 'Assistant'}: "
        f"{_escape_angles(' '.join(message.text.split()))}"
        for message in shown
    )


def map_json(nodes: list[CapabilityNode]) -> str:
    """The nodes the model is shown: id, level, name, parent_id and why, with why null when it is
    not recorded. Angle brackets in a name are escaped by `json_input`."""
    rows: list[JsonValue] = [
        {
            "id": node.id,
            "level": node.level,
            "name": node.name,
            "parent_id": node.parent_id,
            "why": node.why if node.why and node.why.strip() else None,
        }
        for node in nodes
    ]
    return json_input(rows)


def prompt_inputs(
    nodes: list[CapabilityNode],
    scope_ids: list[str],
    chat: ChatRecord,
    current_id: str,
    user_message: str,
) -> dict[str, str]:
    """The prompt's five inputs, built from stored data and never by the model (AIS-18)."""
    return {
        "scope_label": _escape_angles(refine.scope_label(nodes, scope_ids)),
        "scope_ids": json_input(list(scope_ids)),
        "map_json": map_json(refine.nodes_for_prompt(nodes, scope_ids)),
        "recent_messages": history_lines(chat, current_id),
        "user_message": user_message,  # a closing tag in it stops the request (prompt loader)
    }


# --- reading the reply ----------------------------------------------------------------------------


def _text(raw: JsonValue) -> str | None:
    return raw if isinstance(raw, str) else None


def _new_level(raw: JsonValue) -> Literal[2, 3, 4] | None:
    if isinstance(raw, bool) or not isinstance(raw, int):
        return None
    if raw == 2:
        return 2
    if raw == 3:
        return 3
    if raw == 4:
        return 4
    return None


def _new_node(raw: JsonValue) -> StoredNewNode | None:
    if not isinstance(raw, dict):
        return None
    temp_id, name, parent_id, why = (
        _text(raw.get(k)) for k in ("temp_id", "name", "parent_id", "why")
    )
    level = _new_level(raw.get("level"))
    if temp_id is None or name is None or parent_id is None or why is None or level is None:
        return None
    return StoredNewNode(temp_id=temp_id, level=level, name=name, parent_id=parent_id, why=why)


def parse_proposal(
    raw: JsonValue, proposal_id: str
) -> tuple[StoredProposal, list[dict[str, str]]] | None:
    """A proposal from one item of the reply, pending, with the evidence it carried; or None when
    it cannot be read into the stored shape. The reply fitted the schema already: a guard."""
    if not isinstance(raw, dict):
        return None
    targets = raw.get("target_ids")
    nodes_raw = raw.get("new_nodes", [])
    evidence_raw = raw.get("evidence", [])
    count = raw.get("removes_node_count")
    if not isinstance(targets, list) or not isinstance(nodes_raw, list):
        return None
    new_nodes = [_new_node(item) for item in nodes_raw]
    if any(node is None for node in new_nodes):
        return None
    evidence = [
        {key: value for key, value in item.items() if isinstance(value, str)}
        for item in (evidence_raw if isinstance(evidence_raw, list) else [])
        if isinstance(item, dict)
    ]
    try:
        proposal = StoredProposal.model_validate(
            {
                "id": proposal_id,
                "op": raw.get("op"),
                "target_ids": [t for t in targets if isinstance(t, str)],
                "new_name": _text(raw.get("new_name")),
                "new_parent_id": _text(raw.get("new_parent_id")),
                "new_nodes": [node.model_dump() for node in new_nodes if node is not None],
                "removes_node_count": count
                if isinstance(count, int) and not isinstance(count, bool)
                else None,
                "reason": _text(raw.get("reason")),
                "title": "",
                "detail": "",
                "status": "pending",
            }
        )
    except ValidationError:
        return None
    return proposal, evidence


def _reasons(findings: list[Finding], proposal_id: str) -> str:
    """Why one change was not offered, as rules and ids: each finding's reason with the verifier
    that made it, the first few, then a count of the rest."""
    seen: dict[str, None] = {}
    for finding in findings:
        if finding.unit_ref == proposal_id and finding.action == "reject":
            seen[f"{finding.reason} ({finding.verifier})"] = None
    reasons = list(seen)
    shown = reasons[:REASONS_SHOWN]
    more = len(reasons) - len(shown)
    return "; ".join(shown) + (f"; and {more} more" if more > 0 else "")


def not_offered_line(reasons: str) -> str:
    return f"{NOT_OFFERED}: {reasons}."


# --- the pipeline ---------------------------------------------------------------------------------


def build_refine_pipeline(
    *,
    store: MapStore,
    chats: ChatStore,
    initiative_id: str,
    user_message: str,
    user_message_id: str,
    scope_ids: list[str],
    clock: Clock,
) -> PipelineDef:
    work = _Work()

    def current_nodes() -> list[CapabilityNode]:
        """The map as it is now, which must still be a draft."""
        capability_map = store.read_map(initiative_id)
        if capability_map is None:
            raise RunFailed("no_map", "This initiative has no capability map to refine.")
        if capability_map.state == "confirmed":
            raise RunFailed(
                "map_frozen",
                "The map was confirmed while this request was running, so nothing was offered. "
                "Create the next version to change it.",
            )
        return list(capability_map.nodes)

    def collecting(ctx: RunContext) -> None:
        nodes = current_nodes()
        chat = chats.read(initiative_id)
        work.rendered = ctx.render(
            PROMPT_ID, prompt_inputs(nodes, scope_ids, chat, user_message_id, user_message)
        )

    def asking(ctx: RunContext) -> None:
        assert work.rendered is not None  # stage 1 ran and either set it or failed the run
        work.reply = ctx.call(work.rendered, max_tokens=MAX_TOKENS, unit="refine")
        value = ctx.require_units(work.rendered, work.reply, key="proposals")
        if not isinstance(value, dict):
            raise RunFailed(
                "reply_unreadable",
                "The reply was not an object. Nothing was kept.",
                retryable=True,
            )
        work.value = value

    def checking(ctx: RunContext) -> None:
        assert work.rendered is not None and work.reply is not None
        rendered = work.rendered
        nodes = current_nodes()  # the map NOW: it may have changed while the model worked
        raw_items = work.value.get("proposals")
        items = raw_items if isinstance(raw_items, list) else []
        raw_reply = work.reply.raw
        sent = raw_reply.get("proposals") if isinstance(raw_reply, dict) else None
        unfit = max(0, (len(sent) if isinstance(sent, list) else len(items)) - len(items))
        # The prompt names no excluded terms of its own, so the product's default list applies.
        forbidden = rendered.forbidden_terms or DEFAULT_FORBIDDEN_TERMS
        first = chats.read(initiative_id).next_proposal_number()
        run = VerifierRun()
        ids: list[str] = []
        candidates: list[StoredProposal] = []
        findings: list[Finding] = []
        for position, item in enumerate(items):
            proposal_id = f"p-{first + position}"
            ids.append(proposal_id)
            parsed = parse_proposal(item, proposal_id)
            if parsed is None:
                findings.append(
                    Finding(
                        "schema_valid", "the proposal does not fit the expected form", proposal_id
                    )
                )
                continue
            proposal, evidence = parsed
            found = refine.check_proposal(
                nodes, proposal, scope_ids, evidence=evidence, forbidden=forbidden, run=run
            )
            findings.extend(found)
            if not found:
                title, detail = refine.describe_proposal(nodes, proposal)
                candidates.append(proposal.model_copy(update={"title": title, "detail": detail}))
        if not run.names:  # nothing was checked, so the verifiers run on the map as it is
            refine.record_without_proposals(run, nodes)
        message = _text(work.value.get("message")) or ""
        question = (_text(work.value.get("needs_clarification")) or "").strip() or None
        findings.extend(
            refine.check_reply_texts(
                {"message": message, **({"needs_clarification": question} if question else {})},
                forbidden,
                run,
            )
        )
        verified = set(ctx.account(rendered, ids, findings, ran=run.names))
        offered = [proposal for proposal in candidates if proposal.id in verified]
        lines = [
            not_offered_line(_reasons(findings, proposal_id))
            for proposal_id in ids
            if proposal_id not in verified
        ]
        lines.extend(
            not_offered_line("it did not fit the expected form (schema_valid)")
            for _ in range(unfit)
        )
        text = "\n\n".join([question or message, *lines])
        ctx.keep_result(
            {"offered": [{"id": p.id, "op": p.op, "title": p.title} for p in offered]},
            units=len(offered),
        )
        at = clock()

        def add_reply(chat: ChatRecord) -> ChatRecord:
            return chat.with_message(
                ChatMessage(
                    id=chat.next_message_id(),
                    role="assistant",
                    text=text,
                    at=at,
                    proposals=offered,
                    clarification=question,
                    run_id=ctx.run_id,
                    prompt=f"{rendered.prompt_id} v{rendered.version}",
                )
            )

        chats.update(initiative_id, add_reply)

    stages: tuple[tuple[str, Callable[[RunContext], None]], ...] = (
        (STAGE_COLLECTING, collecting),
        (STAGE_ASKING, asking),
        (STAGE_CHECKING, checking),
    )
    return PipelineDef(PIPELINE_ID, tuple(StageDef(name, run) for name, run in stages))


__all__ = [
    "PIPELINE_ID",
    "PROMPT_ID",
    "STAGE_ASKING",
    "STAGE_CHECKING",
    "STAGE_COLLECTING",
    "build_refine_pipeline",
    "history_lines",
    "map_json",
    "parse_proposal",
    "prompt_inputs",
]
