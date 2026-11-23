"""The rules half of the batch stage of the extraction, "Extracting rules and RACI" (M6b; spec 05
DIS-28 to DIS-30, DIS-43; prompt p08.extract_rules).

The evidence units go to the model in parts (the batch engine, `batching.py`): a part is a call
that carries the units of one stretch of the document (each with its `legal_reference` mark) and the
names of the roles the first stage found. The reply is checked as a whole (schema, a temporary id
used twice, an excluded term) and asked again, up to three asks; a reply that is cut off, or that
still fails, is split by the engine. Then each rule is checked on its own: one that fails is
rejected and listed in the run's result, never repaired, never stored.

A stored rule is one `rule` unit, BR-<position>-<number> (`rule_id_for`): its statement is the
source's own words, its actors are role ids (the words "Not stated in source" are not an actor and
leave the list empty), and its Must-Have is the model's proposal with its criteria, the words that
triggered them and the reason, status "proposed". The status is never "confirmed" here: no person
has defined Must-Have for the engagement (DIS-43).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from pydantic import JsonValue

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import RunContext
from ai.runs.context import ParsedReply
from ai.verifiers import id_resolves, norm, units_are_as_is_sources_only
from ai.verifiers.discover_roles import (
    RuleClaim,
    actor_in_list,
    condition_in_unit,
    must_have_has_criteria,
    statement_is_complete_rule,
    statement_is_substring_of_cited_unit,
    trigger_words_in_unit,
    type_in_profile_list,
    units_accounted,
    verify_externally_follows_unit,
)
from ai.verifiers.discover_units import temp_ids_unique
from ai.verifiers.findings import Finding
from ai.verifiers.ran import VerifierRun
from discover.asks import (
    AskFailed,
    FailedAsk,
    ReplyProblem,
    ask,
    excluded_terms_problem,
    parsed,
    run_failure,
)
from discover.assemble import flags_of, live_unit, rejected, rule_confidence_of, step_verification
from discover.batching import Task
from discover.extract_progress import Progress
from discover.extract_work import (
    KIND_RULE,
    MAX_TOKENS_BATCH,
    NOT_STATED,
    PROMPT_RULES,
    RULES_FLOOR,
    ExtractWork,
    created_by,
)
from discover.prompt_inputs import check_size, sources_table, unit_payload
from discover.roles_replies import RulesReply
from discover.work import Environment
from repository.models import Unit

RULE_TYPES_LINE = "Rule types"
VERIFY_EXTERNALLY = "verify_externally"


def profile_rule_types(profile_text: str) -> list[str]:
    """The rule types the engagement profile lists, read from its "Rule types" line. An empty list
    when the profile names none, which then refuses every type but "other"."""
    for line in profile_text.splitlines():
        if RULE_TYPES_LINE not in line or ":" not in line:
            continue
        listed = line.split(":", 1)[1]
        end = listed.find(". If none fits")
        if end >= 0:
            listed = listed[:end]
        return [name.strip().strip(".") for name in listed.split(";") if name.strip()]
    return []


def _legal(unit: Unit) -> bool:
    return bool((unit.model_extra or {}).get("legal_reference"))


def _payload(units: Sequence[Unit]) -> str:
    rows: list[JsonValue] = []
    for unit in units:
        row = unit_payload(unit, with_variant=True)
        row["legal_reference"] = _legal(unit)
        rows.append(row)
    return json_input(rows)


def _reply_checks(reply: ParsedReply, rendered: RenderedPrompt) -> RulesReply:
    page = parsed(RulesReply, reply)
    duplicates = temp_ids_unique([rule.temp_id for rule in page.rules])
    if duplicates:
        raise ReplyProblem("temp_ids_unique", duplicates[0].reason)
    texts = {f"note {n}": note for n, note in enumerate(page.notes, start=1)}
    for n, rule in enumerate(page.rules, start=1):
        for name, value in (
            ("other reason", rule.other_reason),
            ("question hint", rule.question_hint),
            ("must-have reason", rule.must_have.reason),
        ):
            if value:
                texts[f"rule {n} {name}"] = value
    for n, item in enumerate(page.not_a_rule, start=1):
        texts[f"not a rule {n} reason"] = item.reason
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    return page


def _rule_unit(
    rule_id: str,
    ref: str,
    *,
    item_statement: str,
    cited: Sequence[Unit],
    actor_ids: Sequence[str],
    findings: Sequence[Finding],
    extra: Mapping[str, JsonValue],
    verify_externally: bool,
    run_id: str,
    made: str,
) -> Unit:
    first = cited[0] if cited else None
    flags: list[JsonValue] = [*flags_of(findings)]
    if verify_externally:
        flags.append(VERIFY_EXTERNALLY)
    return live_unit(
        unit_id=rule_id,
        kind=KIND_RULE,
        label=item_statement,
        source_id=first.source_id if first else NOT_STATED,
        location=first.location if first else NOT_STATED,
        # A rule joined from neighbouring units shows the quotes of all of them as its evidence, in
        # the order cited, so no part of its statement is left without its source words. Source and
        # location are the first unit's: the units are neighbours in one source.
        excerpt=" ".join(unit.excerpt for unit in cited) if cited else NOT_STATED,
        basis="Stated",
        confidence=rule_confidence_of(cited),
        verification=step_verification(findings, cited),
        flags=flags,
        created_by=made,
        extra={
            **extra,
            "actors": list(actor_ids),
            "confidence_source": "rule",
            "temp_id": ref,
            "run_id": run_id,
        },
    )


@dataclass
class _Batch:
    """What one call of the rules stage made. No id is final until the coordinator keeps it."""

    rules: list[Unit] = field(default_factory=list)
    proposed: int = 0
    verified: int = 0
    rejected_rules: list[JsonValue] = field(default_factory=list)
    not_a_rule: int = 0
    not_accounted: list[JsonValue] = field(default_factory=list)


def rule_id_for(start: int, number: int) -> str:
    """BR-<position of the batch's first unit, 4 digits>-<rule number in the reply, 2 digits>.

    The id depends only on where the batch starts in the units and on the order of the reply, never
    on which batch finished first, so concurrent batches cannot collide and a rerun of the same
    batch gives the same ids. It sorts as written."""
    return f"BR-{start + 1:04d}-{number:02d}"


def _extract_batch(
    ctx: RunContext,
    env: Environment,
    work: ExtractWork,
    units: Sequence[Unit],
    *,
    label: str,
    start: int,
) -> _Batch:
    """One call (on a worker thread): the units of one part of the document, checked and turned
    into rules. It stores nothing; a reply that is cut off or fails its checks raises RunFailed and
    the engine splits the batch."""
    by_id: dict[str, Unit] = {unit.id: unit for unit in units}
    role_ids = {norm(role.label): role.id for role in work.roles}
    role_names = [role.label for role in work.roles]
    payload = _payload(units)
    table = sources_table(env.sources, as_is_only=True)
    roles_json = json_input([{"name": name} for name in role_names])
    check_size("the rules", payload, table, roles_json)
    rendered = ctx.render(
        PROMPT_RULES,
        {"sources_table": table, "units_json": payload, "roles_json": roles_json},
    )
    types = profile_rule_types(rendered.profile.text)
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_BATCH,
            max_tokens_ceiling=None,  # a cut-off is split by the engine, not asked again bigger
            unit=label,
            items_key="rules",
            check=lambda reply: _reply_checks(reply, rendered),
            failed=failed,
        )
    except AskFailed as error:
        work.record_failures(failed)
        raise run_failure(PROMPT_RULES, error) from None
    work.record_failures(failed)

    refs = [rule.temp_id for rule in page.rules]
    legal = {unit.id: _legal(unit) for unit in units}
    # v3 of the prompt does not ask for the two legal flags: they follow the cited units, so the
    # code sets them (a rule is marked "verify externally" exactly when a cited unit is a legal or
    # regulatory reference). v2 still states them, and its value is checked below.
    derived = [any(legal.get(unit_id, False) for unit_id in rule.unit_ids) for rule in page.rules]
    claims = [
        RuleClaim(
            ref=ref,
            statement=rule.statement,
            unit_ids=rule.unit_ids,
            rule_type=rule.type,
            actors=rule.actors,
            condition=rule.condition,
            legal_reference=rule.legal_reference if rule.legal_reference is not None else flag,
            verify_externally=(
                rule.verify_externally if rule.verify_externally is not None else flag
            ),
            must_have=rule.must_have.value,
            criteria=rule.must_have.criteria,
            trigger_words=rule.must_have.trigger_words,
            reason=rule.must_have.reason,
        )
        for ref, rule, flag in zip(refs, page.rules, derived, strict=True)
    ]
    quotes = {unit.id: unit.excerpt for unit in units}
    # Where each unit stands in this call: units are joined into one statement only when they are
    # neighbours in the document and in one source.
    positions = {unit.id: (unit.source_id, index) for index, unit in enumerate(units)}
    cited = [
        (ref, unit) for ref, rule in zip(refs, page.rules, strict=True) for unit in rule.unit_ids
    ]
    run = VerifierRun()
    run.run(id_resolves, cited, set(by_id), what="unit")
    run.run(units_are_as_is_sources_only, cited, {u.id: u.source_id for u in units}, env.roles)
    run.run(statement_is_substring_of_cited_unit, claims, quotes, positions)
    run.run(statement_is_complete_rule, claims)
    run.run(
        units_accounted,
        list(by_id),
        [rule.unit_ids for rule in page.rules],
        [i.unit_id for i in page.not_a_rule],
    )
    run.run(type_in_profile_list, claims, types)
    run.run(must_have_has_criteria, claims)
    run.run(trigger_words_in_unit, claims, quotes)
    run.run(condition_in_unit, claims, quotes, positions)
    run.run(actor_in_list, claims, role_names)
    stated = [
        claim
        for claim, rule in zip(claims, page.rules, strict=True)
        if rule.verify_externally is not None
    ]
    # A flag the code set from the cited units needs no check; one the model stated (v2) does. The
    # check is always called, over an empty list when nothing was stated, so that it is recorded as
    # having run: v2's prompt names it, and a call that proposed no rule must still pass.
    run.run(verify_externally_follows_unit, stated, legal)
    verified = set(ctx.account(rendered, refs, run.findings, ran=run.names))

    made = created_by(PROMPT_RULES, rendered.version)
    batch = _Batch(proposed=len(refs), verified=len(verified), not_a_rule=len(page.not_a_rule))
    for number, (ref, rule, claim) in enumerate(
        zip(refs, page.rules, claims, strict=True), start=1
    ):
        rule_id = rule_id_for(start, number)
        found = [f for f in run.findings if f.unit_ref == ref]
        if ref not in verified:
            batch.rejected_rules.append(
                {
                    "temp_id": ref,
                    "id": rule_id,
                    "reasons": [f.reason for f in found if rejected([f])],
                }
            )
            continue
        cited_units = [by_id[unit] for unit in rule.unit_ids if unit in by_id]
        actor_ids = [role_ids[norm(a)] for a in rule.actors if norm(a) in role_ids]
        batch.rules.append(
            _rule_unit(
                rule_id,
                ref,
                item_statement=rule.statement,
                cited=cited_units,
                actor_ids=actor_ids,
                findings=found,
                verify_externally=claim.verify_externally,
                run_id=ctx.run_id,
                made=made,
                extra={
                    "rule_type": rule.type,
                    "other_reason": rule.other_reason,
                    "actors_not_stated": NOT_STATED in rule.actors,
                    "variants": [rule.variant] if rule.variant else [],
                    "condition": rule.condition,
                    "split_group": rule.split_group,
                    "legal_reference": claim.legal_reference,
                    "unit_ids": [unit.id for unit in cited_units],
                    "question_hint": rule.question_hint,
                    "must_have": {
                        "value": rule.must_have.value,
                        "status": "proposed",
                        "criteria": list(rule.must_have.criteria),
                        "trigger_words": list(rule.must_have.trigger_words),
                        "reason": rule.must_have.reason,
                    },
                },
            )
        )
    batch.not_accounted = sorted(
        (f.unit_ref or "" for f in run.findings if f.verifier == "units_accounted"), key=str
    )
    work.notes.extend(page.notes)
    if page.flags:
        work.notes.append(
            f"{len(page.flags)} instruction(s) found inside the documents were ignored "
            "while extracting the rules."
        )
    return batch


class RulesJob:
    """The rules of every As-Is unit, as tasks for the batch engine.

    The units that no earlier run processed go to the model in parts, concurrently. Each part is
    checked and stored the moment it is back; the ids of the units that were processed are
    recorded, so a Retry asks only for what is left. A part the engine could not process is listed
    with its reason and is not stored."""

    def __init__(
        self,
        ctx: RunContext,
        env: Environment,
        work: ExtractWork,
        progress: Progress,
        *,
        size: int,
    ) -> None:
        self._ctx, self._env, self._work, self._progress = ctx, env, work, progress
        self._size = size
        self._positions = {unit.id: index for index, unit in enumerate(work.units)}
        self._stored: list[Unit] = (
            sorted(env.store.units(env.initiative_id, KIND_RULE), key=lambda u: u.id)
            if progress.rules_processed
            else []
        )
        self._totals = _Batch()
        self._parts_done = 0

    @property
    def remaining(self) -> list[Unit]:
        done = self._progress.rules_processed
        return [unit for unit in self._work.units if unit.id not in done]

    @property
    def complete(self) -> bool:
        return not self.remaining

    def tasks(self) -> list[Task]:
        todo = self.remaining
        return [self._task(todo[i : i + self._size]) for i in range(0, len(todo), self._size)]

    def _task(self, units: Sequence[Unit]) -> Task:
        first, last = self._positions[units[0].id] + 1, self._positions[units[-1].id] + 1
        label = f"rules, units {first} to {last}"

        def split() -> tuple[Task, Task] | None:
            if len(units) <= RULES_FLOOR:
                return None
            middle = len(units) // 2
            return self._task(units[:middle]), self._task(units[middle:])

        return Task(
            label=label,
            size=len(units),
            run=lambda: _extract_batch(
                self._ctx,
                self._env,
                self._work,
                units,
                label=label,
                start=self._positions[units[0].id],
            ),
            commit=lambda result: self._commit(units, result),
            split=split,
            give_up=lambda reason: self._give_up(units, reason),
        )

    def _commit(self, units: Sequence[Unit], result: object) -> None:
        assert isinstance(result, _Batch)
        self._stored = sorted([*self._stored, *result.rules], key=lambda unit: unit.id)
        ids = {unit.id for unit in units}
        self._progress.rules_processed |= ids
        for unit_id in ids:
            self._progress.rules_unprocessed.pop(unit_id, None)
        with self._env.writing():  # the shared lock; refuses if the baseline was frozen meanwhile
            self._env.store.replace_units(self._env.initiative_id, KIND_RULE, self._stored)
            self._progress.write(self._env)
        totals = self._totals
        totals.proposed += result.proposed
        totals.verified += result.verified
        totals.not_a_rule += result.not_a_rule
        totals.rejected_rules.extend(result.rejected_rules)
        totals.not_accounted.extend(result.not_accounted)
        self._parts_done += 1
        # Only what this run verified counts as kept by it; earlier parts are on file already.
        self._work.kept_rules += len(result.rules)
        self._section()
        self._work.keep(self._ctx)

    def _give_up(self, units: Sequence[Unit], reason: str) -> None:
        for unit in units:
            self._progress.rules_unprocessed[unit.id] = reason
        with self._env.writing():
            self._progress.write(self._env)
        self._section()

    def _section(self) -> None:
        totals = self._totals
        self._work.sections["rules"] = {
            "parts_done": self._parts_done,
            "units": len(self._work.units),
            "units_processed": len(self._progress.rules_processed),
            "units_not_processed": [*sorted(self._progress.rules_unprocessed)],
            "proposed": totals.proposed,
            "verified": totals.verified,
            "rejected": totals.proposed - totals.verified,
            "stored": len(self._stored),
            "rejected_rules": totals.rejected_rules,
            "not_a_rule": totals.not_a_rule,
            "units_not_accounted": totals.not_accounted,
        }

    def start_clean(self) -> None:
        """No earlier progress is on file: nothing a former version of this stage stored is kept,
        so no rule can be stored twice."""
        if not self._progress.rules_processed and self._env.store.units(
            self._env.initiative_id, KIND_RULE
        ):
            with self._env.writing():
                self._env.store.replace_units(self._env.initiative_id, KIND_RULE, [])


__all__ = ["RulesJob", "profile_rule_types", "rule_id_for"]
