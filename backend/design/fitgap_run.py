"""The P-10 pipeline: Run Fit-Gap (spec 06 DSV-08 to DSV-10, DSV-20 to DSV-22; spec 02 AIS-11 to
AIS-13; the M7 amendments of 22 Nov 2026).

Three stages, named as the screen shows them, each a real step the product takes:
1. "Reading the target documents"    the target documents Design added are read and split into
                                     evidence units, by Discover's own two reading stages run on the
                                     target documents only (`design.target_store`). Skipped when
                                     there is nothing to read: no target document of Design's own,
                                     or the units already exist (the reference has 25).
2. "Writing the requirement text"    p10.draft_requirements: the neutral "Needed" text of each
                                     requirement. One rule is one requirement and nothing is merged
                                     (Q2): a reply that combines rules is not applied.
3. "Classifying each requirement"    p10.classify_fit_gap: a disposition, a gap type and the target
                                     evidence of each requirement, from the target units only. With
                                     no target unit the stage is Deterministic and calls no model.

The model proposes; scripts verify. A line the verifiers reject is NOT repaired: it becomes Not
Evidenced with a question and says what the model proposed and why that was not kept, so a false
reject can never crash the run or drop a requirement silently (amendment F). A reply that fails its
own checks is thrown away and asked again, up to three asks. A batch that fails all three leaves its
lines "Not recorded" with the reason, the run goes on, and the run ends failed with Retry.

Every stage has its own timeout and its own timing (design.timing), Cancel is heard in each, and
Retry runs only the stages that did not finish, or runs again from a chosen stage.

Small decisions taken here, each [P]:
- [P] Batches: 30 requirements for the text, 20 for the classification, and the classification gives
  the model EVERY target unit in each batch. The units of the batches come to at most 300,000
  characters; beyond that the units that fit are given in source and page order, the search is
  marked "partial", and every Not Evidenced line says so (DSV-20). These are operational values.
- [P] A person's edit is never overwritten by a run: a line a person edited keeps its disposition.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final

from pydantic import JsonValue

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import PipelineDef, RunContext, StageDef
from ai.runs.context import ParsedReply
from ai.runs.models import RunFailed
from ai.verifiers import id_resolves
from ai.verifiers.design_fitgap import (
    FitGapClaim,
    every_requirement_has_an_item,
    gap_type_matches_disposition,
    not_evidenced_cites_nothing,
    not_evidenced_has_question,
    one_item_per_requirement,
    search_partial_follows_coverage,
    trigger_words_in_unit,
    units_are_target_only,
    unsupported_has_explicit_quote,
    unsupported_trigger_is_negative,
)
from ai.verifiers.design_requirements import (
    DraftClaim,
    no_silent_merge,
    rules_accounted,
    scope_scan,
    statement_words_trace_to_rules,
)
from ai.verifiers.findings import REJECT, Finding
from ai.verifiers.ran import VerifierRun
from design import lines
from design.documents import load_target_set
from design.generation import record_generation
from design.models import (
    PIPELINE_FITGAP,
    DesignState,
    Generated,
    SearchCoverage,
    StageKey,
    target_label,
)
from design.questions import with_questions_for
from design.replies import ClassifyReply, DraftReply
from design.store import DesignStore
from design.target_ingest import TargetIngest
from design.target_store import TargetStore
from design.timing import STAGES, StageClockHandle, timed_stage
from discover.asks import (
    AskFailed,
    FailedAsk,
    ReplyProblem,
    ask,
    excluded_terms_problem,
    parsed,
    run_failure,
)
from discover.batching import BatchEngine, Task
from discover.locks import initiative_lock
from discover.prompt_inputs import check_size, unit_payload, units_json
from discover.stage_read import read_documents
from discover.stage_units import extract_units
from discover.stores import KIND_EVIDENCE
from discover.work import Baseline, Environment, Work
from repository.clock import Clock
from repository.interface import Repository
from repository.models import Unit

PROMPT_DRAFT: Final = "p10.draft_requirements"
PROMPT_CLASSIFY: Final = "p10.classify_fit_gap"

STAGE_READING: Final = "Reading the target documents"
STAGE_DRAFTING: Final = "Writing the requirement text"
STAGE_CLASSIFYING: Final = "Classifying each requirement"
STAGE_NAMES: Final = (STAGE_READING, STAGE_DRAFTING, STAGE_CLASSIFYING)
STAGE_KEY_OF: Final[Mapping[str, StageKey]] = {
    STAGE_READING: "reading",
    STAGE_DRAFTING: "drafting",
    STAGE_CLASSIFYING: "classifying",
}

MAX_TOKENS_DRAFT: Final = 16000
MAX_TOKENS_CLASSIFY: Final = 32000
MAX_TOKENS_CEILING: Final = 32000
DRAFT_BATCH: Final = 30
CLASSIFY_BATCH: Final = 20
UNITS_BUDGET_CHARS: Final = 300_000
NO_UNITS_REASON: Final = (
    "No unit could be read from the target documents, so there was nothing to search."
)


@dataclass
class FitGapWork:
    """What the stages of one run share."""

    kept: int = 0
    parameters: dict[str, JsonValue] = field(default_factory=dict)
    failed_asks: list[dict[str, JsonValue]] = field(default_factory=list)
    sections: dict[str, JsonValue] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    coverage: SearchCoverage | None = None
    reading_kept: int = 0
    reading_result: dict[str, JsonValue] = field(default_factory=dict)

    def result(self) -> dict[str, JsonValue]:
        data: dict[str, JsonValue] = {
            "parameters": dict(self.parameters),
            "failed_asks": list(self.failed_asks),
            "kept": {"reading": self.reading_kept, "lines_and_text": self.kept},
            "notes": list(self.notes),
            "reading": dict(self.reading_result),
        }
        data.update(self.sections)
        return data

    def keep(self, ctx: RunContext) -> None:
        ctx.keep_result(self.result(), units=self.kept + self.reading_kept)

    def note_failures(self, failed: list) -> None:  # type: ignore[type-arg]
        for item in failed:
            self.failed_asks.append(
                {
                    "call": item.call,
                    "unit": item.unit,
                    "temp_ids": list(item.temp_ids),
                    "rule": item.rule,
                    "detail": item.detail,
                }
            )
        failed.clear()

    def add_checks(self, names: Sequence[str]) -> None:
        for name in names:
            if name not in self.checks:
                self.checks.append(name)


@dataclass(frozen=True)
class FitGapEnv:
    repository: Repository
    store: DesignStore
    ingest: TargetIngest
    initiative_id: str
    clock: Clock
    #: Stages whose work is done again for every line a person has not edited.
    redo: frozenset[str]
    reference: bool
    discover_version: str | None
    target_words: tuple[str, ...]
    target_name: str | None
    #: A recheck (M7c): classify only these requirements, and leave the generation record alone.
    only: frozenset[str] | None = None
    hint: str | None = None
    #: How many batches of the text and the classification are asked at the same time
    #: (DESIGN_CONCURRENCY). 1 asks them one after another.
    concurrency: int = 1

    @property
    def target_store(self) -> TargetStore:
        return TargetStore(self.repository)


# --- shared helpers ---------------------------------------------------------------------------


def _live(env: FitGapEnv) -> list[Unit]:
    return lines.live(env.store.requirements(env.initiative_id))


def _person_edited(unit: Unit) -> bool:
    return lines.extra(unit).get("edited") is True and lines.disposition_of(unit) is not None


def _write_requirements(env: FitGapEnv, changed: Mapping[str, Unit]) -> None:
    """Store changed requirements, refusing when the version was frozen meanwhile."""
    with initiative_lock(env.initiative_id):
        from design import confirm

        versions = env.store.read_versions(env.initiative_id)
        if confirm.is_frozen(versions):
            raise RunFailed(
                "version_frozen", f"{confirm.frozen_sentence(versions)} The run wrote nothing more."
            )
        stored = env.store.requirements(env.initiative_id)
        env.store.replace_requirements(
            env.initiative_id, [changed.get(unit.id, unit) for unit in stored]
        )


def _mark_done(env: FitGapEnv, key: StageKey) -> None:
    def change(state: DesignState) -> DesignState:
        done = state.completed if key in state.completed else [*state.completed, key]
        left = [item for item in state.redo if item != key]
        return state.model_copy(update={"completed": done, "redo": left})

    env.store.update_state(env.initiative_id, change)


def _done(env: FitGapEnv, key: StageKey) -> bool:
    return key in env.store.read_state(env.initiative_id).completed


def _created_by(prompt: str, version: int) -> str:
    return f"prompt:{prompt}@v{version}"


def _reasons(findings: Sequence[Finding], ref: str) -> str:
    texts = [f.reason for f in findings if f.unit_ref == ref and f.action == REJECT]
    return "; ".join(dict.fromkeys(texts))


# --- stage 1: reading the target documents ------------------------------------------------------


def reading_stage(ctx: RunContext, env: FitGapEnv, work: FitGapWork) -> None:
    with timed_stage(env.store, env.initiative_id, ctx.run_id, "reading", env.clock) as handle:
        ctx.checkpoint()
        if _done(env, "reading") and "reading" not in env.redo:
            handle.skip("Already done in an earlier run.")
            return
        sources = env.ingest.list_sources(env.initiative_id)
        if not sources:
            known = load_target_set(
                env.repository, env.repository.get_initiative(env.initiative_id)
            ).units
            handle.skip(
                "The target units already exist, so nothing was read."
                if known
                else "No target document was added in Design, so there is nothing to read."
            )
            _mark_done(env, "reading")
            return
        read_pages = env.target_store.read_page_text(env.initiative_id)
        unread = [source for source in sources if not read_pages.pages.get(source.id)]
        held = [
            u
            for u in env.target_store.units(env.initiative_id, KIND_EVIDENCE)
            if u.verification != "rejected"
        ]
        if not unread and held:
            handle.skip("The target units already exist.")
            _mark_done(env, "reading")
            return
        m5_env = Environment(
            repository=env.repository,
            store=env.target_store,
            initiative_id=env.initiative_id,
            sources=tuple(sources),
            inventory=env.ingest.inventory(env.initiative_id),
            baseline=Baseline("0.0", ()),
            non_synthetic_sources=0,
            switch_on=True,
            concurrency=env.concurrency,
        )
        m5 = Work()
        read_documents(ctx, m5_env, m5)
        handle.check()
        extract_units(ctx, m5_env, m5)
        work.reading_kept = m5.kept
        work.reading_result = m5.result()
        work.keep(ctx)
        _mark_done(env, "reading")


# --- batches asked at the same time, applied in order ---------------------------------------------


@dataclass(frozen=True)
class _AskFailedResult:
    """A batch whose reply failed its checks in every ask. Its asks that were thrown away travel
    with it, so this thread notes them in order."""

    error: AskFailed
    failed: list[FailedAsk]


def _run_batches(
    ctx: RunContext,
    env: FitGapEnv,
    handle: StageClockHandle,
    count: int,
    ask_one: Callable[[int], object],
    apply: Callable[[int, object | None, str | None], None],
) -> None:
    """Ask the `count` batches `env.concurrency` at a time. `ask_one(index)` runs on a worker and
    only asks and checks. `apply(index, result, reason)` runs on this thread, in the order of the
    batches whichever finished first, so the question ids (FQ-001 ...) and what is stored do not
    depend on the timing; `reason` is set (and `result` is None) for a batch the engine gave up on
    after the API's pushback. The stage limit is looked at before each batch is applied."""
    ready: dict[int, tuple[object | None, str | None]] = {}
    state = {"next": 0}

    def deliver(index: int, result: object | None, reason: str | None) -> None:
        ready[index] = (result, reason)
        while state["next"] in ready:
            handle.check()
            outcome, why = ready.pop(state["next"])
            apply(state["next"], outcome, why)
            state["next"] += 1

    def run_one(index: int) -> object:
        handle.check()  # the limit of the stage is looked at before a batch is asked, as before
        return ask_one(index)

    def task(index: int) -> Task:
        return Task(
            f"batch {index + 1}",
            1,
            lambda: run_one(index),
            lambda result: deliver(index, result, None),
            lambda: None,
            lambda reason: deliver(index, None, reason),
        )

    BatchEngine(ctx, concurrency=env.concurrency).run([task(index) for index in range(count)])


# --- stage 2: the requirement text --------------------------------------------------------------


def _rule_units(env: FitGapEnv) -> dict[str, Unit]:
    return {unit.id: unit for unit in env.repository.list_units(env.initiative_id, "rule")}


def _evidence(env: FitGapEnv) -> dict[str, Unit]:
    return {unit.id: unit for unit in env.repository.list_units(env.initiative_id, KIND_EVIDENCE)}


def _rule_evidence(rule: Unit, evidence: Mapping[str, Unit]) -> list[dict[str, JsonValue]]:
    """What the model is shown as the evidence of a rule: the evidence units it cites and, for a
    rule that records quotes and no unit (the reference initiative's), each quote as an entry of
    its own, named `<rule>.ev-<n>`, with the source and the place the record gives. A quote is
    never changed."""
    extra = lines.extra(rule)
    entries: list[dict[str, JsonValue]] = []
    for unit_id in lines.strings_of(extra.get("unit_ids")):
        if unit_id in evidence:
            entries.append(unit_payload(evidence[unit_id], with_variant=False))
    recorded = extra.get("evidence")
    for number, item in enumerate(recorded if isinstance(recorded, list) else [], start=1):
        if not isinstance(item, dict):
            continue
        quote, doc, loc = item.get("quote"), item.get("doc"), item.get("loc")
        if isinstance(quote, str) and quote.strip():
            entries.append(
                {
                    "id": f"{rule.id}.ev-{number}",
                    "source_id": doc if isinstance(doc, str) else "Not stated in source",
                    "location": loc if isinstance(loc, str) else "Not stated in source",
                    "quote": quote,
                    "kind": None,
                    "subject": None,
                }
            )
    return entries


def _role_names(env: FitGapEnv) -> dict[str, str]:
    """Role id to name, so a rule's actors are given to the model by the names the sources use."""
    return {unit.id: unit.label for unit in env.repository.list_units(env.initiative_id, "role")}


def _rule_payload(
    rule: Unit, names: Mapping[str, str], entries: Sequence[Mapping[str, JsonValue]]
) -> dict[str, JsonValue]:
    extra = lines.extra(rule)
    return {
        "id": rule.id,
        "statement": rule.label,
        "unit_ids": [str(entry["id"]) for entry in entries],
        "type": extra.get("rule_type") if isinstance(extra.get("rule_type"), str) else None,
        "actors": [names.get(a, a) for a in lines.strings_of(extra.get("actors"))],
        "condition": extra.get("condition") if isinstance(extra.get("condition"), str) else None,
        "variant": next(iter(lines.strings_of(extra.get("variants"))), None),
        "split_group": extra.get("split_group")
        if isinstance(extra.get("split_group"), str)
        else None,
        "legal_reference": extra.get("legal_reference")
        if isinstance(extra.get("legal_reference"), (str, bool))
        else None,
    }


def _sources_rows(source_ids: Sequence[str]) -> str:
    ids = sorted({sid for sid in source_ids if sid})
    rows: list[JsonValue] = [
        {"id": sid, "issue": "Not provided", "precedence": "Not provided"} for sid in ids
    ]
    return json_input(rows)


def _draft_reply_checks(
    reply: ParsedReply, rendered: RenderedPrompt, rule_ids: set[str]
) -> DraftReply:
    page = parsed(DraftReply, reply)
    temp = [item.temp_id for item in page.requirements]
    if len(set(temp)) != len(temp):
        raise ReplyProblem("temp_ids_unique", "a temporary id is used twice")
    claims = [
        DraftClaim(item.temp_id, item.rule_ids, item.statement, item.merge_reason)
        for item in page.requirements
    ]
    missing = [
        f
        for f in rules_accounted(claims, [e.rule_id for e in page.excluded], rule_ids)
        if f.unit_ref in rule_ids
    ]
    if missing:
        raise ReplyProblem("rules_accounted", missing[0].reason)
    # Notes are not checked for excluded terms: the prompts tell the model to say in `notes` what
    # it left out, which names the term. They are not shown on any screen.
    texts: dict[str, str] = {}
    for item in page.requirements:
        texts[f"{item.temp_id} statement"] = item.statement
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    return page


def drafting_stage(ctx: RunContext, env: FitGapEnv, work: FitGapWork) -> None:
    with timed_stage(env.store, env.initiative_id, ctx.run_id, "drafting", env.clock) as handle:
        ctx.checkpoint()
        if _done(env, "drafting") and "drafting" not in env.redo:
            handle.skip("Already done in an earlier run.")
            return
        rules = _rule_units(env)
        todo: list[tuple[Unit, Unit]] = []
        for unit in _live(env):
            if lines.needed_text(unit) is not None and "drafting" not in env.redo:
                continue
            rule = next((rules[r] for r in lines.rule_ids(unit) if r in rules), None)
            if rule is not None:
                todo.append((unit, rule))
        if not todo:
            handle.skip("Every requirement already has its text, or has no rule behind it.")
            _mark_done(env, "drafting")
            return
        evidence = _evidence(env)
        names = _role_names(env)
        batches = [todo[start : start + DRAFT_BATCH] for start in range(0, len(todo), DRAFT_BATCH)]
        totals = {"done": 0, "failed": 0}

        def apply_draft(index: int, outcome: object | None, why: str | None) -> None:
            if outcome is None:
                work.notes.append(
                    f"Part {index + 1} of the requirement text could not be asked after retries "
                    f"({(why or '').rsplit(': ', 1)[-1]}). Retry from this stage asks again."
                )
                totals["failed"] += 1
                return
            assert isinstance(outcome, (_DraftAsked, _AskFailedResult))
            kept, failed = _commit_draft(ctx, env, work, batches[index], names, outcome)
            totals["done"] += kept
            totals["failed"] += int(failed)

        _run_batches(
            ctx,
            env,
            handle,
            len(batches),
            lambda index: _ask_draft(ctx, batches[index], evidence, names),
            apply_draft,
        )
        done, failed_batches = totals["done"], totals["failed"]
        work.sections["drafting"] = {"requirements": len(todo), "texts_kept": done}
        work.keep(ctx)
        if failed_batches:
            raise RunFailed(
                "drafting_failed",
                f"{failed_batches} part(s) of the requirement text failed their checks after three "
                "asks, so those requirements have no Needed text. What was kept stays. Retry from "
                "this stage asks again for them.",
                retryable=True,
            )
        _mark_done(env, "drafting")


@dataclass(frozen=True)
class _DraftAsked:
    rendered: RenderedPrompt
    page: DraftReply
    rule_ids: set[str]
    cited_ids: list[str]
    failed: list[FailedAsk]


def _ask_draft(
    ctx: RunContext,
    batch: Sequence[tuple[Unit, Unit]],
    evidence: Mapping[str, Unit],
    names: Mapping[str, str],
) -> _DraftAsked | _AskFailedResult:
    """Worker part of one batch of the text: build the prompt, ask, check the reply as a whole."""
    rules = [rule for _, rule in batch]
    rule_ids = {rule.id for rule in rules}
    by_rule_entries = {rule.id: _rule_evidence(rule, evidence) for rule in rules}
    entries = [entry for found in by_rule_entries.values() for entry in found]
    cited_ids = sorted({str(entry["id"]) for entry in entries})
    rules_json = json_input([_rule_payload(r, names, by_rule_entries[r.id]) for r in rules])
    units = json_input([entry for entry in entries])
    table = _sources_rows([str(entry["source_id"]) for entry in entries])
    check_size("the requirement text", rules_json, units, table)
    rendered = ctx.render(
        PROMPT_DRAFT, {"sources_table": table, "rules_json": rules_json, "units_json": units}
    )
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_DRAFT,
            max_tokens_ceiling=MAX_TOKENS_CEILING,
            unit="requirement text",
            items_key="requirements",
            check=lambda reply: _draft_reply_checks(reply, rendered, rule_ids),
            failed=failed,
        )
    except AskFailed as error:
        return _AskFailedResult(error, failed)
    return _DraftAsked(rendered, page, rule_ids, cited_ids, failed)


def _commit_draft(
    ctx: RunContext,
    env: FitGapEnv,
    work: FitGapWork,
    batch: Sequence[tuple[Unit, Unit]],
    names: Mapping[str, str],
    outcome: _DraftAsked | _AskFailedResult,
) -> tuple[int, bool]:
    """The part of one batch that is made on this thread, in the order of the batches."""
    work.note_failures(outcome.failed)
    if isinstance(outcome, _AskFailedResult):
        work.notes.append(run_failure(PROMPT_DRAFT, outcome.error).message)
        return 0, True
    kept = _apply_draft(
        ctx,
        env,
        work,
        outcome.rendered,
        outcome.page,
        batch,
        outcome.rule_ids,
        outcome.cited_ids,
        names,
    )
    return kept, False


def _apply_draft(
    ctx: RunContext,
    env: FitGapEnv,
    work: FitGapWork,
    rendered: RenderedPrompt,
    page: DraftReply,
    batch: Sequence[tuple[Unit, Unit]],
    rule_ids: set[str],
    cited_ids: Sequence[str],
    names: Mapping[str, str],
) -> int:
    claims = [
        DraftClaim(item.temp_id, item.rule_ids, item.statement, item.merge_reason)
        for item in page.requirements
    ]
    rule_texts = {
        rule.id: " ".join(
            [
                rule.label,
                rule.excerpt,
                *(names.get(a, a) for a in lines.strings_of(lines.extra(rule).get("actors"))),
            ]
            + [str(lines.extra(rule).get("condition") or "")]
        )
        for _, rule in batch
    }
    run = VerifierRun()
    run.run(
        id_resolves,
        [(c.ref, rule) for c in claims for rule in c.rule_ids],
        rule_ids,
        what="rule",
    )
    run.run(
        id_resolves,
        [(item.temp_id, unit) for item in page.requirements for unit in item.unit_ids],
        set(cited_ids),
        what="unit",
    )
    run.run(rules_accounted, claims, [e.rule_id for e in page.excluded], rule_ids)
    run.run(statement_words_trace_to_rules, claims, rule_texts)
    run.run(
        scope_scan,
        {c.ref: c.statement for c in claims},
        terms=tuple(rendered.forbidden_terms or ()) or _default_terms(),
        target_words=env.target_words,
    )
    run.run(no_silent_merge, claims)
    verified = set(ctx.account(rendered, [c.ref for c in claims], run.findings, ran=run.names))
    work.add_checks(run.names)
    by_rule = {rule.id: unit for unit, rule in batch}
    now = env.clock()
    changed: dict[str, Unit] = {}
    questions = env.store.questions(env.initiative_id)
    kept = 0
    for item in page.requirements:
        if item.temp_id not in verified:
            continue
        owners = [by_rule[r] for r in dict.fromkeys(item.rule_ids) if r in by_rule]
        if len(owners) != 1 or len(set(item.rule_ids)) != 1:
            # Q2: nothing is merged. The text is not applied; the reason becomes a question.
            for owner in owners:
                reason = (item.merge_reason or item.conflict_hint or "").strip()
                text = (
                    "The model suggested combining this with another requirement"
                    + (f": {reason}" if reason else ".")
                    + " Is it one obligation or more?"
                )
                questions = with_questions_for(questions, owner, text, now, "merge")
            continue
        changed[owners[0].id] = lines.with_needed(
            owners[0], item.statement, run_id=ctx.run_id, prompt=PROMPT_DRAFT, at=now
        )
        kept += 1
    if changed:
        _write_requirements(env, changed)
    env.store.replace_questions(env.initiative_id, questions)
    work.kept += kept
    return kept


def _default_terms() -> tuple[str, ...]:
    from ai.verifiers import DEFAULT_FORBIDDEN_TERMS

    return tuple(DEFAULT_FORBIDDEN_TERMS)


# --- stage 3: classifying each requirement ------------------------------------------------------


def _classify_payload(unit: Unit, rules: Mapping[str, Unit]) -> dict[str, JsonValue]:
    rule = next((rules[r] for r in lines.rule_ids(unit) if r in rules), None)
    extra = lines.extra(rule) if rule is not None else {}
    rule_type = extra.get("rule_type")
    return {
        "id": unit.id,
        "statement": lines.needed_text(unit) or lines.text_of(unit, "description") or unit.label,
        "as_is_unit_ids": [u for u in lines.strings_of(extra.get("unit_ids"))],
        "type": rule_type if isinstance(rule_type, str) else None,
    }


def _sources_for_units(units: Sequence[Unit]) -> str:
    ids = sorted({unit.source_id for unit in units})
    return json_input(
        [
            {"id": sid, "role": "Target", "issue": "Not provided", "precedence": "Not provided"}
            for sid in ids
        ]
    )


def _units_within_budget(units: Sequence[Unit]) -> tuple[list[Unit], SearchCoverage]:
    """Every target unit, in source and page order, while they fit; the search is partial when some
    did not (DSV-20)."""
    ordered = sorted(units, key=lambda u: (u.source_id, u.location, u.id))
    kept: list[Unit] = []
    size = 0
    for unit in ordered:
        cost = len(unit.excerpt) + len(unit.id) + len(unit.location) + 80
        if size + cost > UNITS_BUDGET_CHARS:
            return kept, "partial"
        kept.append(unit)
        size += cost
    return kept, "complete"


def _classify_checks(
    reply: ParsedReply, rendered: RenderedPrompt, requirement_ids: Sequence[str]
) -> ClassifyReply:
    page = parsed(ClassifyReply, reply)
    ids = [item.req_id for item in page.items]
    problems = [
        *every_requirement_has_an_item(requirement_ids, ids),
        *one_item_per_requirement(ids),
    ]
    if problems:
        raise ReplyProblem(problems[0].verifier, problems[0].reason)
    texts: dict[str, str] = {}  # notes: see the drafting check
    for item in page.items:
        for name, value in (
            ("reading", item.reading),
            ("reason", item.gap_reason),
            ("local change", item.local_change),
            ("question", item.question_to_ask),
        ):
            if value:
                texts[f"{item.req_id} {name}"] = value
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    return page


def _not_evidenced(
    unit: Unit,
    *,
    reason: str | None,
    proposed: str | None,
    partial: bool,
    run_id: str | None,
    at: str,
    why: str,
    question: str | None = None,
    verification: str = "verified",
) -> dict[str, JsonValue]:
    return lines.line_record(
        disposition="Not Evidenced",
        gap_type="None",
        gap_reason=why,
        target_unit_ids=[],
        trigger_words=[],
        reading=None,
        local_change=None,
        question_to_ask=question or lines.default_question(unit),
        search_partial=partial,
        basis="Inferred",
        confidence="Not recorded",
        provenance="Automated",
        verification=verification,
        run_id=run_id,
        at=at,
        rejected_reason=reason,
        proposed_disposition=proposed,
    )


def classifying_stage(ctx: RunContext, env: FitGapEnv, work: FitGapWork) -> None:
    with timed_stage(env.store, env.initiative_id, ctx.run_id, "classifying", env.clock) as handle:
        ctx.checkpoint()
        if _done(env, "classifying") and "classifying" not in env.redo:
            handle.skip("Already done in an earlier run.")
            return
        record = env.repository.get_initiative(env.initiative_id)
        target = load_target_set(env.repository, record)
        redo_all = "classifying" in env.redo
        todo = [
            unit
            for unit in _live(env)
            if not _person_edited(unit)
            and (redo_all or lines.disposition_of(unit) is None)
            and (env.only is None or unit.id in env.only)
        ]
        if not todo:
            handle.skip("Every requirement already has a disposition.")
            if env.only is None:
                _mark_done(env, "classifying")
                _finish(ctx, env, work, "complete" if target.units else None)
            return
        if not target.units:
            _deterministic(ctx, env, work, todo, handle)
            return
        units, coverage = _units_within_budget(target.units)
        work.coverage = coverage
        if env.hint:
            work.parameters["recheck_hint"] = env.hint
        work.parameters.update(
            {
                "classify_batch": CLASSIFY_BATCH,
                "units_budget_chars": UNITS_BUDGET_CHARS,
                "target_units": len(target.units),
                "target_units_given": len(units),
                "search_coverage": coverage,
            }
        )
        rules = _rule_units(env)
        target_json = units_json(units, with_variant=False)  # the same text in every batch
        table = _sources_for_units(units)
        batches = [
            todo[start : start + CLASSIFY_BATCH] for start in range(0, len(todo), CLASSIFY_BATCH)
        ]
        failures_in = {"count": 0}

        def apply_classify(index: int, outcome: object | None, why: str | None) -> None:
            if outcome is None:
                outcome = why or "the API did not answer"
            assert isinstance(outcome, (_ClassAsked, _AskFailedResult, str))
            failures_in["count"] += _commit_classify(
                ctx, env, work, batches[index], units, coverage, outcome
            )

        _run_batches(
            ctx,
            env,
            handle,
            len(batches),
            lambda index: _ask_classify(ctx, batches[index], rules, target_json, table, coverage),
            apply_classify,
        )
        failures = failures_in["count"]
        work.keep(ctx)
        if failures:
            raise RunFailed(
                "classification_failed",
                f"{failures} part(s) of the fit-gap failed their checks after three asks, so those "
                "lines have no new disposition: a line that had one keeps it, and a line that had "
                "none is Not recorded and says why. Retry from this stage asks again for them.",
                retryable=True,
            )
        if env.only is None:
            _mark_done(env, "classifying")
            _finish(ctx, env, work, coverage)


def _deterministic(
    ctx: RunContext,
    env: FitGapEnv,
    work: FitGapWork,
    todo: Sequence[Unit],
    handle: StageClockHandle,
) -> None:
    """No target unit: every line without a person's edit is Not Evidenced and adds a question. No
    model is called (Deterministic)."""
    now = env.clock()
    changed: dict[str, Unit] = {}
    questions = env.store.questions(env.initiative_id)
    for unit in todo:
        updated = lines.with_fit_gap(
            unit,
            _not_evidenced(
                unit,
                reason=None,
                proposed=None,
                partial=False,
                run_id=ctx.run_id,
                at=now,
                why=NO_UNITS_REASON,
            ),
        )
        changed[unit.id] = updated
        questions = with_questions_for(
            questions, updated, lines.default_question(unit), now, "deterministic"
        )
    _write_requirements(env, changed)
    env.store.replace_questions(env.initiative_id, questions)
    if env.hint:
        work.parameters["recheck_hint"] = env.hint
    work.sections["classifying"] = {"mode": "deterministic", "lines": len(todo)}
    work.notes.append("The classification made no model call: there was no target unit.")
    work.keep(ctx)
    handle.skip("Deterministic: there was no target unit, so every line is Not Evidenced.")
    if env.only is None:
        _mark_done(env, "classifying")
        _finish(ctx, env, work, None)


def _finish(
    ctx: RunContext, env: FitGapEnv, work: FitGapWork, coverage: SearchCoverage | None
) -> None:
    record_generation(
        env.store,
        env.initiative_id,
        Generated(
            at=env.clock(),
            mode="live",
            run_id=ctx.run_id,
            discover_version=env.discover_version,
            target_label=env.target_name,
            search_coverage=coverage,
            documents=len(
                load_target_set(
                    env.repository, env.repository.get_initiative(env.initiative_id)
                ).documents
            ),
        ),
        checks=work.checks or ["No model check ran: the classification was Deterministic"],
        completed=list(STAGES),
    )


@dataclass(frozen=True)
class _ClassAsked:
    rendered: RenderedPrompt
    page: ClassifyReply
    failed: list[FailedAsk]


def _ask_classify(
    ctx: RunContext,
    batch: Sequence[Unit],
    rules: Mapping[str, Unit],
    target_json: str,
    table: str,
    coverage: SearchCoverage,
) -> _ClassAsked | _AskFailedResult:
    """Worker part of one batch of the classification: build the prompt, ask, check the reply."""
    requirement_ids = [unit.id for unit in batch]
    requirements_json = json_input([_classify_payload(unit, rules) for unit in batch])
    check_size("the classification", requirements_json, target_json, table)
    rendered = ctx.render(
        PROMPT_CLASSIFY,
        {
            "sources_table": table,
            "requirements_json": requirements_json,
            "target_units_json": target_json,
            "search_coverage": coverage,
        },
    )
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_CLASSIFY,
            max_tokens_ceiling=MAX_TOKENS_CEILING,
            unit="fit-gap",
            items_key="items",
            check=lambda reply: _classify_checks(reply, rendered, requirement_ids),
            failed=failed,
        )
    except AskFailed as error:
        return _AskFailedResult(error, failed)
    return _ClassAsked(rendered, page, failed)


def _commit_classify(
    ctx: RunContext,
    env: FitGapEnv,
    work: FitGapWork,
    batch: Sequence[Unit],
    units: Sequence[Unit],
    coverage: SearchCoverage,
    outcome: _ClassAsked | _AskFailedResult | str,
) -> int:
    """The part of one batch that is made on this thread, in the order of the batches: the checks of
    every line, the requirements, the questions. A string is the reason the engine gave up on the
    batch after the API's pushback. Returns 1 for a batch that gave no classification."""
    requirement_ids = [unit.id for unit in batch]
    now = env.clock()
    if not isinstance(outcome, _ClassAsked):
        if isinstance(outcome, _AskFailedResult):
            work.note_failures(outcome.failed)
            work.notes.append(run_failure(PROMPT_CLASSIFY, outcome.error).message)
            why = f"Not classified: the model's reply failed its checks ({outcome.error.rule})."
        else:
            cause = outcome.rsplit(": ", 1)[-1]
            work.notes.append(
                f"Part of the fit-gap could not be asked after retries ({cause}). "
                "Retry from this stage asks again."
            )
            why = "Not classified: the model could not be reached after retries."
        # A line that already has a disposition from an earlier run keeps it: a failed run never
        # takes away what an earlier one made. Only a line with none says why it has none.
        _write_requirements(
            env,
            {
                unit.id: lines.with_fit_gap(
                    unit,
                    {
                        "disposition": None,
                        "rejected_reason": why,
                        "run_id": ctx.run_id,
                        "at": now,
                    },
                )
                for unit in batch
                if lines.disposition_of(unit) is None
            },
        )
        return 1
    rendered, page = outcome.rendered, outcome.page
    work.note_failures(outcome.failed)
    claims = [
        FitGapClaim(
            ref=item.req_id,
            req_id=item.req_id,
            disposition=item.disposition,
            gap_type=item.gap_type,
            target_unit_ids=item.target_unit_ids,
            trigger_words=item.trigger_words,
            question_to_ask=item.question_to_ask,
            search_partial=item.search_partial,
        )
        for item in page.items
    ]
    quotes = {unit.id: unit.excerpt for unit in units}
    run = VerifierRun()
    run.run(every_requirement_has_an_item, requirement_ids, [c.req_id for c in claims])
    run.run(one_item_per_requirement, [c.req_id for c in claims])
    run.run(
        id_resolves,
        [(c.ref, c.req_id) for c in claims],
        set(requirement_ids),
        what="requirement",
    )
    run.run(
        id_resolves,
        [(c.ref, unit) for c in claims for unit in c.target_unit_ids],
        set(quotes),
        what="unit",
    )
    run.run(units_are_target_only, claims, set(quotes))
    run.run(trigger_words_in_unit, claims, quotes)
    run.run(unsupported_has_explicit_quote, claims)
    run.run(unsupported_trigger_is_negative, claims, quotes)
    run.run(not_evidenced_cites_nothing, claims)
    run.run(not_evidenced_has_question, claims)
    run.run(gap_type_matches_disposition, claims)
    run.run(search_partial_follows_coverage, claims, coverage)
    verified = set(ctx.account(rendered, [c.ref for c in claims], run.findings, ran=run.names))
    work.add_checks(run.names)
    made = _created_by(PROMPT_CLASSIFY, rendered.version)
    by_req = {item.req_id: item for item in page.items}
    changed: dict[str, Unit] = {}
    questions = env.store.questions(env.initiative_id)
    stored_ok = 0
    for unit in batch:
        item = by_req[unit.id]
        partial = coverage == "partial"
        if unit.id in verified:
            record = lines.line_record(
                disposition=item.disposition,
                gap_type=item.gap_type,
                gap_reason=item.gap_reason or None,
                target_unit_ids=item.target_unit_ids,
                trigger_words=item.trigger_words,
                reading=item.reading or None,
                local_change=item.local_change,
                question_to_ask=item.question_to_ask,
                search_partial=item.disposition == "Not Evidenced" and partial,
                basis=item.basis,
                confidence=item.confidence,
                provenance="Automated",
                verification="verified",
                run_id=ctx.run_id,
                at=now,
            )
            record["created_by"] = made
            stored_ok += 1
        else:
            record = _not_evidenced(
                unit,
                reason=_reasons(run.findings, unit.id) or "The line did not pass its checks.",
                proposed=item.disposition,
                partial=partial,
                run_id=ctx.run_id,
                at=now,
                why="The model's proposal did not pass its checks, so no disposition was kept.",
            )
        updated = lines.with_fit_gap(unit, record)
        changed[unit.id] = updated
        if record["disposition"] == "Not Evidenced":
            question = record.get("question_to_ask")
            questions = _replace_question(questions, updated, str(question), now, made)
    _write_requirements(env, changed)
    env.store.replace_questions(env.initiative_id, questions)
    work.kept += stored_ok
    return 0


def _replace_question(
    questions: Sequence[Unit], requirement: Unit, text: str, at: str, how: str
) -> list[Unit]:
    from design.questions import question_req

    kept = [q for q in questions if question_req(q) != requirement.id]
    return with_questions_for(kept, requirement, text, at, how)


# --- the pipeline -------------------------------------------------------------------------------


def build_fitgap_pipeline(env: FitGapEnv) -> PipelineDef:
    """The three stages, with a fresh `FitGapWork` for this run."""
    work = FitGapWork()
    stages: tuple[StageDef, ...] = (
        StageDef(STAGE_READING, lambda ctx: reading_stage(ctx, env, work)),
        StageDef(STAGE_DRAFTING, lambda ctx: drafting_stage(ctx, env, work)),
        StageDef(STAGE_CLASSIFYING, lambda ctx: classifying_stage(ctx, env, work)),
    )
    return PipelineDef(PIPELINE_FITGAP, stages)


def build_env(
    repository: Repository,
    initiative_id: str,
    clock: Clock,
    *,
    redo: frozenset[str],
    discover_version: str | None,
    only: frozenset[str] | None = None,
    hint: str | None = None,
    concurrency: int = 1,
) -> FitGapEnv:
    store = DesignStore(repository)
    profile = store.read_target(initiative_id).profile
    words = (
        () if profile is None else tuple(w for w in (profile.vendor, profile.product) if w.strip())
    )
    record = repository.get_initiative(initiative_id)
    return FitGapEnv(
        repository=repository,
        store=store,
        ingest=TargetIngest(repository, clock=clock),
        initiative_id=initiative_id,
        clock=clock,
        redo=redo,
        reference=record.reference,
        discover_version=discover_version,
        target_words=words,
        target_name=None if profile is None else target_label(profile),
        only=only,
        hint=hint,
        concurrency=max(1, concurrency),
    )


__all__ = [
    "CLASSIFY_BATCH",
    "DRAFT_BATCH",
    "STAGE_CLASSIFYING",
    "STAGE_DRAFTING",
    "STAGE_KEY_OF",
    "STAGE_NAMES",
    "STAGE_READING",
    "UNITS_BUDGET_CHARS",
    "FitGapEnv",
    "FitGapWork",
    "build_env",
    "build_fitgap_pipeline",
]
