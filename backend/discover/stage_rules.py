"""Stage 2 of the extraction run, "Extracting the rules" (M6b; spec 05 DIS-28 to DIS-30, DIS-43;
prompt p08.extract_rules).

One call carries every As-Is evidence unit (with its `legal_reference` mark) and the names of the
roles the first stage found. The reply is checked as a whole (schema, a temporary id used twice, an
excluded term) and asked again, up to three asks in all. Then each rule is checked on its own: one
that fails is rejected and listed in the run's result, never repaired, never stored.

A stored rule is one `rule` unit, BR-01 ...: its statement is the source's own words, its actors
are role ids (the words "Not stated in source" are not an actor and leave the list empty), and its
Must-Have is the model's proposal with its criteria, the words that triggered them and the reason,
status "proposed". The status is never "confirmed" here: no person has defined Must-Have for the
engagement (DIS-43).
"""

from collections.abc import Mapping, Sequence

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
from discover.extract_work import (
    KIND_RULE,
    MAX_TOKENS_RULES,
    NOT_STATED,
    PROMPT_RULES,
    ExtractWork,
    created_by,
)
from discover.prompt_inputs import check_size, sources_table, unit_payload
from discover.roles_replies import RulesReply
from discover.work import MAX_TOKENS_CEILING, Environment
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
        excerpt=first.excerpt if first else NOT_STATED,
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


def extract_rules(ctx: RunContext, env: Environment, work: ExtractWork) -> None:
    """Stores the rules that passed their checks."""
    units = work.units
    by_id: dict[str, Unit] = {unit.id: unit for unit in units}
    role_units = work.roles
    role_ids = {norm(role.label): role.id for role in role_units}
    role_names = [role.label for role in role_units]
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
            max_tokens=MAX_TOKENS_RULES,
            max_tokens_ceiling=MAX_TOKENS_CEILING,
            unit="rules",
            items_key="rules",
            check=lambda reply: _reply_checks(reply, rendered),
            failed=failed,
        )
    except AskFailed as error:
        work.record_failures(failed)
        raise run_failure(PROMPT_RULES, error) from None
    work.record_failures(failed)

    refs = [rule.temp_id for rule in page.rules]
    claims = [
        RuleClaim(
            ref=ref,
            statement=rule.statement,
            unit_ids=rule.unit_ids,
            rule_type=rule.type,
            actors=rule.actors,
            condition=rule.condition,
            legal_reference=rule.legal_reference,
            verify_externally=rule.verify_externally,
            must_have=rule.must_have.value,
            criteria=rule.must_have.criteria,
            trigger_words=rule.must_have.trigger_words,
            reason=rule.must_have.reason,
        )
        for ref, rule in zip(refs, page.rules, strict=True)
    ]
    quotes = {unit.id: unit.excerpt for unit in units}
    legal = {unit.id: _legal(unit) for unit in units}
    cited = [
        (ref, unit) for ref, rule in zip(refs, page.rules, strict=True) for unit in rule.unit_ids
    ]
    run = VerifierRun()
    run.run(id_resolves, cited, set(by_id), what="unit")
    run.run(units_are_as_is_sources_only, cited, {u.id: u.source_id for u in units}, env.roles)
    run.run(statement_is_substring_of_cited_unit, claims, quotes)
    run.run(
        units_accounted,
        list(by_id),
        [rule.unit_ids for rule in page.rules],
        [i.unit_id for i in page.not_a_rule],
    )
    run.run(type_in_profile_list, claims, types)
    run.run(must_have_has_criteria, claims)
    run.run(trigger_words_in_unit, claims, quotes)
    run.run(condition_in_unit, claims, quotes)
    run.run(actor_in_list, claims, role_names)
    run.run(verify_externally_follows_unit, claims, legal)
    verified = set(ctx.account(rendered, refs, run.findings, ran=run.names))

    made = created_by(PROMPT_RULES, rendered.version)
    rules: list[Unit] = []
    rejected_rules: list[JsonValue] = []
    for number, (ref, rule) in enumerate(zip(refs, page.rules, strict=True), start=1):
        rule_id = f"BR-{number:02d}"
        found = [f for f in run.findings if f.unit_ref == ref]
        if ref not in verified:
            rejected_rules.append(
                {
                    "temp_id": ref,
                    "id": rule_id,
                    "reasons": [f.reason for f in found if rejected([f])],
                }
            )
            continue
        cited_units = [by_id[unit] for unit in rule.unit_ids if unit in by_id]
        actor_ids = [role_ids[norm(a)] for a in rule.actors if norm(a) in role_ids]
        rules.append(
            _rule_unit(
                rule_id,
                ref,
                item_statement=rule.statement,
                cited=cited_units,
                actor_ids=actor_ids,
                findings=found,
                verify_externally=rule.verify_externally,
                run_id=ctx.run_id,
                made=made,
                extra={
                    "rule_type": rule.type,
                    "other_reason": rule.other_reason,
                    "actors_not_stated": NOT_STATED in rule.actors,
                    "variants": [rule.variant] if rule.variant else [],
                    "condition": rule.condition,
                    "split_group": rule.split_group,
                    "legal_reference": rule.legal_reference,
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
    with env.writing():
        env.store.replace_units(env.initiative_id, KIND_RULE, rules)
        env.store.mark_complete(env.initiative_id, "rules")
    work.kept_rules = len(rules)
    work.notes.extend(page.notes)
    if page.flags:
        work.notes.append(
            f"{len(page.flags)} instruction(s) found inside the documents were ignored "
            "while extracting the rules."
        )
    not_accounted: list[JsonValue] = [
        f.unit_ref or "" for f in run.findings if f.verifier == "units_accounted"
    ]
    not_accounted.sort(key=str)
    work.sections["rules"] = {
        "proposed": len(refs),
        "verified": len(verified),
        "rejected": len(refs) - len(verified),
        "stored": len(rules),
        "rejected_rules": rejected_rules,
        "not_a_rule": len(page.not_a_rule),
        "units_not_accounted": not_accounted,
    }
    work.keep(ctx)


__all__ = ["extract_rules", "profile_rule_types"]
