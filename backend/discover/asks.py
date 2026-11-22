"""Asking the model again when a reply fails its own checks (M5 plan, "Pipeline pattern"; M4
decision 46; spec 02 AIS-07, AIS-08, 4.6).

A reply that fails its checks (it does not fit its schema, a unit does not fit, the same temporary
id is used twice, a unit cites a page that is not in its call, an excluded term appears in text the
model wrote) is THROWN AWAY, never repaired, and the model is asked again, up to three asks in all.
Each failed ask is on the run record (a warning naming the rule, and the reply itself in
response.json), and the units of a failed ask stay on the run as (call, temporary id) only. If all
three asks fail, the caller decides what that ends: the page, the call, or the run, and it names the
rule.

Small decisions taken here, each [P] (a proposal, not agreed):
- [P] `check` is a function that either returns the typed reply or raises ReplyProblem(rule,
  detail). A reason names the rule and the position, never the model's text.
- [P] An excluded term is looked for in text the MODEL wrote (notes, reasons, why, what differs),
  never in a quote, a label or a name copied from a document: the sources may legitimately say it.
- [P] A gateway failure that can be retried (it ended after the gateway's own retries) ends the call
  like three failed asks do; one that cannot be retried ends the run.
"""

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from pydantic import BaseModel, ValidationError

from ai.gateway import ImageInput
from ai.prompt_loader import RenderedPrompt
from ai.runs import RunContext
from ai.runs.context import ParsedReply
from ai.runs.models import RunFailed
from ai.verifiers import DEFAULT_FORBIDDEN_TERMS, forbidden_terms_absent
from ai.verifiers.findings import REJECT

MAX_ASKS: Final = 3
_TEMP_ID: Final = re.compile(r"[a-z]-[0-9]{1,6}")
MAX_DETAIL: Final = 240
#: Failures of a call that are not the call's fault: the run cannot go on, whatever the call is.
FATAL_KINDS: Final = frozenset({"config", "prompt", "verifier_missing"})


class ReplyProblem(Exception):
    """A reply cannot be used, and the rule it broke."""

    def __init__(self, rule: str, detail: str) -> None:
        super().__init__(f"{rule}: {detail}")
        self.rule = rule
        self.detail = detail[:MAX_DETAIL]


class AskFailed(Exception):
    """Every ask failed its checks. `rule` and `detail` are those of the last one."""

    def __init__(self, rule: str, detail: str, asks: int) -> None:
        super().__init__(f"{rule}: {detail}")
        self.rule = rule
        self.detail = detail
        self.asks = asks


@dataclass(frozen=True)
class FailedAsk:
    """One reply that was thrown away: which call of the run, the temporary ids it held (the only
    trace of its units) and the rule."""

    call: int
    unit: str
    temp_ids: tuple[str, ...]
    rule: str
    detail: str


def parsed[T: BaseModel](model: type[T], reply: ParsedReply) -> T:
    """The reply as `model`. A reply that is not usable (it did not parse, or did not fit its
    schema) or does not fit the typed shape is a problem of the rule schema_valid."""
    if not reply.usable or reply.value is None:
        first = reply.findings[0] if reply.findings else None
        where = f" at {first.unit_ref}" if first is not None and first.unit_ref else ""
        what = first.reason if first is not None else "it did not parse"
        raise ReplyProblem(
            "schema_valid", f"the reply does not fit the expected form{where}: {what}"
        )
    try:
        return model.model_validate(reply.value)
    except ValidationError:
        raise ReplyProblem("schema_valid", "the reply does not fit the expected form") from None


def temp_ids_of(reply: ParsedReply, key: str) -> tuple[str, ...]:
    """The temporary ids of the items under `key` in whatever parsed of the reply, so a failed ask
    can say what it held. Only an id of the form u-1 is kept: it comes from the model."""
    raw = reply.raw
    items = raw.get(key) if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return ()
    found: list[str] = []
    for item in items:
        temp = item.get("temp_id") if isinstance(item, dict) else None
        if isinstance(temp, str) and _TEMP_ID.fullmatch(temp):
            found.append(temp)
    return tuple(found)


def excluded_terms_problem(
    texts: Mapping[str, str], terms: Sequence[str] | None = None
) -> ReplyProblem | None:
    """The problem when an excluded term is in text the model wrote, else None. With no terms of
    its own the prompt gets the product's default list (the same choice the Frame prompts make)."""
    use = tuple(terms) if terms else DEFAULT_FORBIDDEN_TERMS
    found = [f for f in forbidden_terms_absent(texts, use) if f.action == REJECT]
    if not found:
        return None
    first = found[0]
    where = f" in {first.unit_ref}" if first.unit_ref else ""
    return ReplyProblem("forbidden_terms_absent", f"{first.reason}{where}")


def ask[T](
    ctx: RunContext,
    rendered: RenderedPrompt,
    *,
    max_tokens: int,
    unit: str,
    check: Callable[[ParsedReply], T],
    items_key: str | None = None,
    images: Sequence[ImageInput] = (),
    failed: list[FailedAsk] | None = None,
    max_tokens_ceiling: int | None = None,
) -> tuple[ParsedReply, T]:
    """Ask, check, and ask again up to three times in all. Returns the reply and what `check` made
    of it. Raises AskFailed after three failed asks, RunCancelled on Cancel, and RunFailed when the
    run cannot go on (a gateway failure that is not retryable).

    A reply that is cut off at `max_tokens` cannot be used and would be cut off again. With a
    `max_tokens_ceiling` it is thrown away and the same prompt is asked again with room for twice as
    many tokens, up to the ceiling, before the cut-off ends the call. That is not a failed ask: the
    reply was not wrong, only too long, and the asks are not counted."""
    last = ReplyProblem("schema_valid", "no reply")
    limit = max_tokens
    attempt = 0
    while attempt < MAX_ASKS:
        attempt += 1
        try:
            reply = ctx.call(rendered, max_tokens=limit, unit=unit, images=images)
        except RunFailed as error:
            if error.kind == "truncated" and max_tokens_ceiling and limit < max_tokens_ceiling:
                larger = min(limit * 2, max_tokens_ceiling)
                ctx.warn(
                    f"The reply for {unit} was cut off at {limit} tokens. The model is asked again "
                    f"with room for {larger}."
                )
                limit = larger
                attempt -= 1  # too long is not a failed ask
                continue
            raise
        try:
            return reply, check(reply)
        except ReplyProblem as problem:
            last = problem
        if failed is not None:
            ids = temp_ids_of(reply, items_key) if items_key else ()
            failed.append(FailedAsk(reply.call, unit, ids, last.rule, last.detail))
        if attempt < MAX_ASKS:
            ctx.warn(
                f"The reply for {unit} did not pass its checks ({last.rule}: {last.detail}). "
                f"It was not repaired; the model was asked again (attempt {attempt + 1} of "
                f"{MAX_ASKS})."
            )
    raise AskFailed(last.rule, last.detail, MAX_ASKS)


def call_failed(error: RunFailed) -> bool:
    """True when a RunFailed from a call is the call's own failure (the gateway gave up after its
    retries), so the call is listed and the run goes on. False when the run cannot go on."""
    return error.retryable and error.kind not in FATAL_KINDS


def run_failure(prompt_label: str, error: AskFailed) -> RunFailed:
    """The failure of a stage that makes one call: it names the rule, says nothing was kept from
    the reply, and offers Retry (spec 02 4.6, AIS-13)."""
    return RunFailed(
        "reply_rejected",
        f"The model's reply for {prompt_label} did not pass its checks in {error.asks} asks "
        f"({error.rule}: {error.detail}). It was not repaired and nothing from it was kept. "
        "Retry asks again.",
        retryable=True,
    )


__all__ = [
    "MAX_ASKS",
    "AskFailed",
    "FailedAsk",
    "ReplyProblem",
    "ask",
    "call_failed",
    "excluded_terms_problem",
    "parsed",
    "run_failure",
    "temp_ids_of",
]
