"""The P-04 pipeline: generate a capability map (spec 04 FRM-09 to FRM-13, FRM-22, FRM-23).

The stages are the real steps the product performs, and nothing else is shown (FRM-23):
reading what the user wrote, one model call, reading and sorting the reply against the schema,
the structure check, and saving. The model proposes; the scripts below verify; a map that fails any
check is NOT stored or shown (DR-3): the run fails with the rule and the node references named, and
Retry is offered. A map that passes is stored as a hypothesis: origin generated, status proposed,
basis Inferred, provenance Automated (FRM-12).
"""

import re
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field
from typing import Final

from pydantic import JsonValue

from ai.prompt_loader import RenderedPrompt
from ai.runs import PipelineDef, RunContext, RunFailed, StageDef
from ai.runs.context import ParsedReply
from ai.verifiers import (
    Finding,
    MapNode,
    forbidden_terms_absent,
    framework_null_or_named_with_why,
    no_duplicate_names_under_one_parent,
    parent_exists_one_level_up,
    single_root,
    structure_four_levels,
    unique_ids,
    why_present,
)
from ai.verifiers.findings import REJECT
from ai.verifiers.ran import VerifierRun
from frame.models import (
    CapabilityMap,
    CapabilityNode,
    FrameInputs,
    Framework,
    MapChecks,
    NodeSource,
    to_level,
)
from frame.store import MapStore

PROMPT_ID: Final = "p04.generate_capability_map"
PIPELINE_ID: Final = "P-04"
MAX_TOKENS: Final = 16000
# The model is asked at most this many times for one map. A reply that fails its checks is never
# repaired (non-negotiable 3); it is thrown away and the model is asked again, because another reply
# usually fits: one stray character in one of a hundred items is a common way for a reply to fail.
MAX_ASKS: Final = 3

STAGE_READING: Final = "Reading what you wrote"
STAGE_BUILDING: Final = "Building the map"
STAGE_PARSING: Final = "Reading the reply"
STAGE_CHECKING: Final = "Checking the structure"
STAGE_SAVING: Final = "Saving the map"


@dataclass(frozen=True)
class ReviewBounds:
    """The reviewer's bounds from the prompt's meta. A result outside them is a WARNING in the
    review, never a failure and never a target (the prompt's own note)."""

    level_2_groups: tuple[int, int]
    level_3_per_group: tuple[int, int]
    level_4_per_capability: tuple[int, int]


@dataclass
class _Work:
    """What one stage hands the next. A run is driven by one thread, so this is not shared."""

    rendered: RenderedPrompt | None = None
    reply: ParsedReply | None = None
    value: dict[str, JsonValue] = field(default_factory=dict)
    nodes: list[CapabilityNode] = field(default_factory=list)
    framework: Framework | None = None
    notes: list[str] = field(default_factory=list)
    checks: MapChecks | None = None


def review_bounds_from(meta: Mapping[str, JsonValue]) -> ReviewBounds | None:
    """The reviewer's bounds from a prompt's meta.json, or None when it names none."""
    raw = meta.get("review_bounds")
    if not isinstance(raw, dict):
        return None

    def pair(key: str) -> tuple[int, int] | None:
        value = raw.get(key)
        if (
            isinstance(value, list)
            and len(value) == 2
            and all(isinstance(n, int) and not isinstance(n, bool) for n in value)
        ):
            low, high = value
            assert isinstance(low, int) and isinstance(high, int)
            return low, high
        return None

    groups, per_group, per_capability = (
        pair("level_2_groups"),
        pair("level_3_per_group"),
        pair("level_4_per_capability"),
    )
    if groups is None or per_group is None or per_capability is None:
        return None
    return ReviewBounds(groups, per_group, per_capability)


def prompt_inputs(name: str, industry: str, inputs: FrameInputs) -> dict[str, str]:
    """The prompt's inputs as text. An empty optional input is shown by the loader as "Not
    provided", so the prompt never claims a role or a KPI the user did not give (FRM-03)."""
    return {
        "initiative_name": name,
        "industry": industry,
        "exercise_about": inputs.exercise_about,
        "who_for": ", ".join(inputs.who_for),
        "kpis": ", ".join(inputs.kpis),
        "extra_context": inputs.extra_context,
    }


def _as_dict(value: JsonValue) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise RunFailed(
            "reply_unreadable", "The reply was not an object. Nothing was kept.", retryable=True
        )
    return value


def _nodes_from_reply(
    value: Mapping[str, JsonValue], run_id: str, where: str
) -> list[CapabilityNode]:
    raw = value.get("nodes")
    items = raw if isinstance(raw, list) else []
    nodes: list[CapabilityNode] = []
    for item in items:
        entry = _as_dict(item)
        level = to_level(entry.get("level"))
        parent = entry.get("parent_id")
        why = entry.get("why")
        node_id, name = entry.get("id"), entry.get("name")
        if not isinstance(node_id, str) or not isinstance(name, str) or level is None:
            continue  # the schema check already rejected a unit that does not fit
        nodes.append(
            CapabilityNode(
                id=node_id,
                level=level,
                name=name,
                parent_id=parent if isinstance(parent, str) else None,
                why=why if isinstance(why, str) else None,
                status="proposed",
                origin="generated",
                basis="Inferred",
                provenance="Automated",
                verification="verified",
                source=NodeSource(kind="run", ref=run_id, location=where),
            )
        )
    return nodes


def _unit_count(value: JsonValue | None) -> int:
    """How many items the reply lists under `nodes`; 0 when it has none."""
    items = value.get("nodes") if isinstance(value, dict) else None
    return len(items) if isinstance(items, list) else 0


def _dropped_ids(raw: JsonValue | None, kept: JsonValue) -> str:
    """ " (ids 1.1.2 and 1.1.5)" for the items taken out of the reply, or "" when none can be named.
    Only characters an id can hold are shown: the id comes from the model."""
    before = raw.get("nodes") if isinstance(raw, dict) else None
    after = kept.get("nodes") if isinstance(kept, dict) else None
    if not isinstance(before, list) or not isinstance(after, list):
        return ""
    kept_items = [id(item) for item in after]
    ids: list[str] = []
    for item in before:
        if id(item) in kept_items:
            continue
        raw_id = item.get("id") if isinstance(item, dict) else None
        ids.append(re.sub(r"[^0-9A-Za-z._-]", "", str(raw_id))[:20] or "?")
    if not ids:
        return ""
    shown = ", ".join(ids[:3]) + (f" and {len(ids) - 3} more" if len(ids) > 3 else "")
    return f" ({'id' if len(ids) == 1 else 'ids'} {shown})"


def _framework(value: Mapping[str, JsonValue]) -> Framework | None:
    raw = value.get("framework")
    if not isinstance(raw, dict):
        return None
    name, why = raw.get("name"), raw.get("why")
    return Framework(
        name=name if isinstance(name, str) else None, why=why if isinstance(why, str) else ""
    )


def _reply_problem(rendered: RenderedPrompt, reply: ParsedReply) -> str | None:
    """Why this reply cannot become a map, in a few words (rules and item ids, never the model's
    text), or None when every check passes. The same checks run again in the later stages; running
    them here decides whether to ask again, and records nothing."""
    if reply.value is None or reply.findings:
        raw = reply.raw
        nodes = raw.get("nodes") if isinstance(raw, dict) else None
        if isinstance(nodes, list) and reply.findings:
            first = reply.findings[0]
            where = first.unit_ref or "the reply"
            return f"{where} {first.reason}"[:160]
        return "it did not fit the expected form"
    value = _as_dict(reply.value)
    framework = value.get("framework")
    raw_notes = value.get("notes")
    notes = [n for n in raw_notes if isinstance(n, str)] if isinstance(raw_notes, list) else []
    run = check_generated(
        _nodes_from_reply(value, "check", "check"),
        framework if isinstance(framework, dict) else {},
        notes,
        rendered.forbidden_terms,
    )
    rejected = [f for f in run.findings if f.action == REJECT]
    if rejected:
        first = rejected[0]
        where = f"{first.verifier}: " + (f"{first.unit_ref} " if first.unit_ref else "")
        return f"{where}{first.reason}"[:160]
    return None


def size_warnings(nodes: Sequence[CapabilityNode], bounds: ReviewBounds | None) -> list[str]:
    """Review warnings when the map's shape is outside the reviewer's bounds. Never a failure."""
    if bounds is None:
        return []
    groups = [node for node in nodes if node.level == 2]
    warnings: list[str] = []

    def outside(count: int, low_high: tuple[int, int]) -> bool:
        return count < low_high[0] or count > low_high[1]

    if outside(len(groups), bounds.level_2_groups):
        low, high = bounds.level_2_groups
        warnings.append(
            f"The map has {len(groups)} level 2 groups; a reviewer expects {low} to {high}. "
            "This is a warning, not a failure."
        )
    for level, parent_level, label, low_high in (
        (3, 2, "capabilities under a group", bounds.level_3_per_group),
        (4, 3, "sub-capabilities under a capability", bounds.level_4_per_capability),
    ):
        parents = [node for node in nodes if node.level == parent_level]
        odd = [
            parent.id
            for parent in parents
            if outside(
                sum(1 for node in nodes if node.level == level and node.parent_id == parent.id),
                low_high,
            )
        ]
        if odd:
            low, high = low_high
            shown = ", ".join(odd[:3]) + (f" and {len(odd) - 3} more" if len(odd) > 3 else "")
            warnings.append(
                f"{len(odd)} branch(es) have a number of {label} outside {low} to {high} "
                f"({shown}). This is a warning, not a failure."
            )
    return warnings


def check_generated(
    nodes: Sequence[CapabilityNode],
    framework: Mapping[str, JsonValue],
    notes: Sequence[str],
    forbidden: Sequence[str],
) -> VerifierRun:
    """Every verifier the p04 prompt names, run over the proposed map. `names` of the result is
    what ran."""
    run = VerifierRun()
    checked = [MapNode(n.id, n.level, n.name, n.parent_id, n.why or "") for n in nodes]
    run.run(structure_four_levels, checked)
    run.run(single_root, checked)
    run.run(parent_exists_one_level_up, checked)
    run.run(unique_ids, checked)
    run.run(no_duplicate_names_under_one_parent, checked)
    run.run(why_present, checked)
    run.run(framework_null_or_named_with_why, framework)
    texts: dict[str, str] = {}
    for node in nodes:
        texts[f"{node.id} name"] = node.name
        if node.why:
            texts[f"{node.id} why"] = node.why
    raw_why = framework.get("why")
    if isinstance(raw_why, str):
        texts["framework why"] = raw_why
    for index, note in enumerate(notes):
        texts[f"note {index + 1}"] = note
    run.run(forbidden_terms_absent, texts, forbidden)
    return run


def as_whole_map_findings(findings: Sequence[Finding]) -> list[Finding]:
    """Findings about the map as a whole, with the node named in the reason (DR-3). A map is one
    thing: a single bad node fails the map and none of it is kept, and the reason still says which
    node and which rule (FRM-11)."""
    return [
        Finding(
            finding.verifier,
            f"node {finding.unit_ref}: {finding.reason}" if finding.unit_ref else finding.reason,
            None,
            finding.action,
        )
        for finding in findings
    ]


def build_generate_pipeline(
    *,
    store: MapStore,
    initiative_id: str,
    name: str,
    industry: str,
    inputs: FrameInputs,
    bounds: ReviewBounds | None,
    lock: AbstractContextManager[object] | None = None,
) -> PipelineDef:
    work = _Work()
    # The service's lock, so the last check and the write of the map cannot interleave with an
    # import into the same initiative.
    guard: AbstractContextManager[object] = lock if lock is not None else nullcontext()

    def reading(ctx: RunContext) -> None:
        work.rendered = ctx.render(PROMPT_ID, prompt_inputs(name, industry, inputs))

    def building(ctx: RunContext) -> None:
        assert work.rendered is not None  # stage 1 ran and either set it or failed the run
        reply = ctx.call(work.rendered, max_tokens=MAX_TOKENS, unit="map")
        for attempt in range(2, MAX_ASKS + 1):
            problem = _reply_problem(work.rendered, reply)
            if problem is None:
                break
            ctx.warn(
                f"The reply did not pass its checks ({problem}). "
                f"It was not repaired; the model was asked again (attempt {attempt} of {MAX_ASKS})."
            )
            reply = ctx.call(work.rendered, max_tokens=MAX_TOKENS, unit="map")
        work.reply = reply

    def parsing(ctx: RunContext) -> None:
        assert work.rendered is not None and work.reply is not None
        work.value = _as_dict(ctx.require_units(work.rendered, work.reply, key="nodes"))
        # A map is one thing (DR-3). A unit taken out for not fitting its schema would leave a map
        # with a hole that nothing on the review screen shows, so the run fails and keeps nothing;
        # the run record still names each unit and its rule.
        dropped = _unit_count(work.reply.raw) - _unit_count(work.value)
        if dropped > 0:
            raise RunFailed(
                "structure",
                f"{dropped} proposed item(s){_dropped_ids(work.reply.raw, work.value)} did not fit "
                "the expected form (schema_valid), so the map would be incomplete. Nothing was "
                f"kept. The model was asked {MAX_ASKS} times. Retrying may give a complete map.",
                retryable=True,
            )
        where = f"{work.rendered.prompt_id} v{work.rendered.version}"
        work.nodes = _nodes_from_reply(work.value, ctx.run_id, where)
        work.framework = _framework(work.value)
        raw_notes = work.value.get("notes")
        work.notes = (
            [n for n in raw_notes if isinstance(n, str)] if isinstance(raw_notes, list) else []
        )

    def checking(ctx: RunContext) -> None:
        assert work.rendered is not None
        framework = work.value.get("framework")
        run = check_generated(
            work.nodes,
            framework if isinstance(framework, dict) else {},
            work.notes,
            work.rendered.forbidden_terms,
        )
        warnings = size_warnings(work.nodes, bounds)
        findings = as_whole_map_findings(run.findings)
        ids = [node.id for node in work.nodes]
        ctx.account(work.rendered, ids, findings, ran=run.names)
        for text in warnings:
            ctx.warn(text)
        if not ids:
            raise RunFailed(
                "structure", "The reply held no capabilities. Nothing was kept.", retryable=True
            )
        work.checks = MapChecks(run=run.names, warnings=warnings)

    def saving(ctx: RunContext) -> None:
        assert work.checks is not None
        with guard:
            _save_map(ctx)

    def _save_map(ctx: RunContext) -> None:
        assert work.checks is not None
        if store.read_stored(initiative_id) is not None:
            # A model was imported into this initiative while the map was being built (another
            # tab): the person's map is kept and this one is not written over it.
            raise RunFailed(
                "map_exists",
                "A map was added to this initiative while this one was being built. "
                "The existing map was kept and this one was not saved.",
                retryable=False,
            )
        capability_map = CapabilityMap(
            version=None,  # a label only exists once the baseline is confirmed (FRM-18)
            state="draft",
            mode="generated",
            framework=work.framework,
            run_id=ctx.run_id,
            nodes=work.nodes,
            checks=work.checks,
            notes=work.notes,
        )
        store.write_map(initiative_id, capability_map)
        ctx.keep_result(
            {
                "nodes": len(work.nodes),
                "framework": work.framework.name if work.framework else None,
            },
            units=len(work.nodes),
        )

    stages: tuple[tuple[str, Callable[[RunContext], None]], ...] = (
        (STAGE_READING, reading),
        (STAGE_BUILDING, building),
        (STAGE_PARSING, parsing),
        (STAGE_CHECKING, checking),
        (STAGE_SAVING, saving),
    )
    return PipelineDef(PIPELINE_ID, tuple(StageDef(stage, run) for stage, run in stages))


__all__ = [
    "PIPELINE_ID",
    "PROMPT_ID",
    "ReviewBounds",
    "build_generate_pipeline",
    "check_generated",
    "prompt_inputs",
    "review_bounds_from",
    "size_warnings",
]
