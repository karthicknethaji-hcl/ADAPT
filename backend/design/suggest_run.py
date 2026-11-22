"""The P-09 pipeline: Suggest Options (spec 06 DSV-03; prompt p09.suggest_targets).

One stage, "Suggesting solution categories". The model is given the confirmed map's groups and
capabilities and findings built by code (below); it returns categories of solution and, only where
it
is confident they exist, example products. It is Gen AI with basis General Knowledge: nothing is
researched, ranked or described as meeting the target state. Every suggestion is badged "Basis:
General Knowledge" and "Verify Externally" on screen, and the answer says its knowledge may be out
of
date.

The model proposes; scripts verify. A category or a product that fails its checks is NOT repaired:
it is left out of what is kept and listed on the run with the rule. What passes is stored in the
`design_suggestions` record, in the order the model gave it, and a product's pick id is its position
("0.1": the second product of the first category).

Findings keys (spec gap G16, [P]), all computed by code from stored data, never by the model:
`cap.<id>.status` (a capability group or capability and whether the as-is documents evidence it),
`rules.type.<type>` (how many rules of a type the documents state), `must_have.<criterion>` (a
Must-Have criterion some rule fired), `variants.<name>` (a variant of the as-is process).
"""

from collections.abc import Sequence
from typing import Final

from pydantic import JsonValue, TypeAdapter

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import PipelineDef, RunContext, StageDef
from ai.runs.context import ParsedReply
from ai.verifiers import DEFAULT_FORBIDDEN_TERMS, forbidden_terms_absent, id_resolves
from ai.verifiers.design_requirements import (
    ProductClaim,
    driven_by_keys_exist,
    product_order_is_alphabetical,
    unsure_products_are_category_only,
    vendor_and_product_together,
)
from ai.verifiers.ran import VerifierRun
from design import lines
from design.models import PIPELINE_SUGGEST, RECORD_SUGGESTIONS
from design.replies import SuggestReply
from design.schemas import CategoryOut, ProductOut, SuggestionsOut
from design.store import DesignStore
from design.timing import timed_stage
from discover import coverage_read, live_views, source_roles
from discover.asks import AskFailed, ReplyProblem, ask, excluded_terms_problem, parsed, run_failure
from discover.ingest import DiscoverIngest
from discover.stores import KIND_EVIDENCE, KIND_STEP
from frame.store import MapStore
from repository.clock import Clock
from repository.errors import RecordNotFound
from repository.interface import Repository
from repository.models import InitiativeRecord, Unit

PROMPT_SUGGEST: Final = "p09.suggest_targets"
STAGE_SUGGESTING: Final = "Suggesting solution categories"
MAX_TOKENS_SUGGEST: Final = 16000
MAX_TOKENS_CEILING: Final = 32000
NOT_RECORDED: Final = "Not recorded"
_SUGGESTIONS: Final = TypeAdapter(SuggestionsOut)


# --- what the model is given ---------------------------------------------------------------------


def capability_rows(repository: Repository, initiative_id: str) -> list[dict[str, JsonValue]]:
    """The groups and capabilities (levels 2 and 3) of the map: id, level, name."""
    found = MapStore(repository).read_map(initiative_id)
    if found is None:
        return []
    return [
        {"id": node.id, "level": node.level, "name": node.name}
        for node in found.nodes
        if node.level in (2, 3)
    ]


def _as_is(repository: Repository, record: InitiativeRecord) -> frozenset[str]:
    if record.reference:
        return source_roles.as_is_source_ids(source_roles.REFERENCE_SOURCE_ROLES)
    roles = {s.id: s.role for s in DiscoverIngest(repository).list_sources(record.id)}
    return source_roles.as_is_source_ids(roles)


def findings_for(repository: Repository, record: InitiativeRecord) -> list[dict[str, JsonValue]]:
    """The facts the model may use about the client's situation, each with a key (G16)."""
    initiative_id = record.id
    out: list[dict[str, JsonValue]] = []
    evidence = repository.list_units(initiative_id, KIND_EVIDENCE)
    counted = coverage_read.counted_units(evidence, _as_is(repository, record))
    by_l3: dict[str, list[Unit]] = {}
    for unit in counted:
        placed = live_views.placement(live_views.extra_of(unit))
        if placed is not None and placed.l3_id is not None:
            by_l3.setdefault(placed.l3_id, []).append(unit)
    for row in capability_rows(repository, initiative_id):
        node_id = str(row["id"])
        if row["level"] == 3 and node_id in by_l3:
            status = coverage_read.status_of(by_l3[node_id])
            out.append(
                {
                    "key": f"cap.{node_id}.status",
                    "statement": f"The capability {row['name']} is {str(status).lower()} in the "
                    "as-is documents.",
                }
            )
    rules = [r for r in repository.list_units(initiative_id, "rule") if r.review != "rejected"]
    types: dict[str, int] = {}
    criteria: dict[str, int] = {}
    for rule in rules:
        extra = lines.extra(rule)
        rule_type = extra.get("rule_type")
        if isinstance(rule_type, str) and rule_type.strip():
            types[rule_type] = types.get(rule_type, 0) + 1
        must = extra.get("must_have")
        for criterion in lines.strings_of(must.get("criteria") if isinstance(must, dict) else None):
            criteria[criterion] = criteria.get(criterion, 0) + 1
    for name, count in sorted(types.items()):
        out.append(
            {
                "key": f"rules.type.{name}",
                "statement": f"The documents state {count} rule(s) of the type {name}.",
            }
        )
    for name, count in sorted(criteria.items()):
        out.append(
            {
                "key": f"must_have.{name}",
                "statement": f"{count} rule(s) fire the Must-Have criterion {name}.",
            }
        )
    variants = sorted(
        {
            v
            for step in repository.list_units(initiative_id, KIND_STEP)
            if step.verification != "rejected"
            for v in [live_views.text(live_views.extra_of(step), "variant")]
            if v
        }
    )
    for name in variants:
        out.append(
            {"key": f"variants.{name}", "statement": f"The as-is process has a variant {name}."}
        )
    return out


def _frame_inputs(record: InitiativeRecord) -> tuple[str, str]:
    inputs = (record.frame or {}).get("inputs") if isinstance(record.frame, dict) else None
    about = inputs.get("exercise_about") if isinstance(inputs, dict) else None
    industry = record.industry
    return (
        industry.strip() if isinstance(industry, str) and industry.strip() else NOT_RECORDED,
        about.strip() if isinstance(about, str) and about.strip() else NOT_RECORDED,
    )


# --- the stage -----------------------------------------------------------------------------------


def _checks(reply: ParsedReply, rendered: RenderedPrompt) -> SuggestReply:
    page = parsed(SuggestReply, reply)
    # The model's notes are not checked for excluded terms here: the prompt tells it to say in
    # `notes` what it left out ("no ranking given"), which names the term it was told to avoid. A
    # note that holds one is simply not shown (see the stage); it never fails the reply.
    texts: dict[str, str] = {}
    for i, category in enumerate(page.categories):
        texts[f"cat-{i + 1} reason"] = category.why_relevant
        for j, product in enumerate(category.products):
            texts[f"cat-{i + 1}.prod-{j + 1} fit"] = product.fit_line
            texts[f"cat-{i + 1}.prod-{j + 1} watch"] = product.watch_out
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    if not page.categories:
        raise ReplyProblem("schema_valid", "the reply holds no category")
    return page


def suggest_stage(
    ctx: RunContext,
    repository: Repository,
    store: DesignStore,
    clock: Clock,
    initiative_id: str,
) -> None:
    with timed_stage(store, initiative_id, ctx.run_id, "suggesting", clock) as handle:
        ctx.checkpoint()
        record = repository.get_initiative(initiative_id)
        nodes = capability_rows(repository, initiative_id)
        found = findings_for(repository, record)
        industry, about = _frame_inputs(record)
        rendered = ctx.render(
            PROMPT_SUGGEST,
            {
                "initiative_name": record.name,
                "industry": industry,
                "exercise_about": about,
                "capability_nodes_json": json_input([row for row in nodes]),
                "findings_json": json_input([row for row in found]),
            },
        )
        handle.check()
        try:
            _, page = ask(
                ctx,
                rendered,
                max_tokens=MAX_TOKENS_SUGGEST,
                max_tokens_ceiling=MAX_TOKENS_CEILING,
                unit="suggestions",
                items_key="categories",
                check=lambda reply: _checks(reply, rendered),
            )
        except AskFailed as error:
            raise run_failure(PROMPT_SUGGEST, error) from None
        keep = _verify(
            ctx, rendered, page, {str(n["id"]) for n in nodes}, {str(f["key"]) for f in found}
        )
        shown = _notes_without_excluded_terms(ctx, page.notes, rendered.forbidden_terms)
        stored = _build(keep, page, ctx.run_id, clock(), shown)
        store.write_record(
            initiative_id, RECORD_SUGGESTIONS, _SUGGESTIONS.dump_python(stored, mode="json")
        )
        ctx.keep_result(
            {
                "categories": len(stored.categories),
                "products": sum(len(c.products) for c in stored.categories),
                "notes": list(shown),
            },
            units=sum(1 + len(c.products) for c in stored.categories),
        )


def _verify(
    ctx: RunContext,
    rendered: RenderedPrompt,
    page: SuggestReply,
    capability_ids: set[str],
    keys: set[str],
) -> set[str]:
    """The refs of the categories and products that passed. A category's ref is `cat-1`, a product's
    `cat-1.prod-2`."""
    run = VerifierRun()
    cats = [(f"cat-{i + 1}", c) for i, c in enumerate(page.categories)]
    claims: list[tuple[str, Sequence[ProductClaim]]] = []
    refs: list[str] = []
    flat: list[ProductClaim] = []
    for ref, category in cats:
        refs.append(ref)
        row = [
            ProductClaim(f"{ref}.prod-{j + 1}", p.vendor, p.product, p.name_certainty)
            for j, p in enumerate(category.products)
        ]
        claims.append((ref, row))
        flat.extend(row)
        refs.extend(claim.ref for claim in row)
    run.run(driven_by_keys_exist, [(ref, c.driven_by) for ref, c in cats], keys)
    run.run(
        id_resolves,
        [
            (f"{ref}.prod-{j + 1}", cap)
            for ref, c in cats
            for j, p in enumerate(c.products)
            for cap in p.commonly_considered_for
        ],
        capability_ids,
        what="capability",
    )
    run.run(vendor_and_product_together, flat)
    run.run(unsure_products_are_category_only, flat)
    run.run(product_order_is_alphabetical, claims)
    texts = {
        **{f"{ref} reason": c.why_relevant for ref, c in cats},
        **{
            f"{ref}.prod-{j + 1} {name}": value
            for ref, c in cats
            for j, p in enumerate(c.products)
            for name, value in (("fit", p.fit_line), ("watch", p.watch_out))
        },
    }
    run.run(forbidden_terms_absent, texts, tuple(rendered.forbidden_terms or ()))
    verified = set(ctx.account(rendered, refs, run.findings, ran=run.names))
    return verified


def _notes_without_excluded_terms(
    ctx: RunContext, notes: Sequence[str], forbidden: Sequence[str] | None
) -> list[str]:
    """The notes that may be shown. A note with an excluded term in it is left out and the run says
    how many were (the model's own report of what it left out is not a reason to lose the
    answer)."""
    terms = tuple(forbidden or ()) or DEFAULT_FORBIDDEN_TERMS
    kept = [n for n in notes if not forbidden_terms_absent({"note": n}, terms)]
    if len(kept) != len(notes):
        ctx.warn(
            f"{len(notes) - len(kept)} note(s) from the model were not shown: each holds a term "
            "the product leaves out."
        )
    return kept


def _build(
    verified: set[str], page: SuggestReply, run_id: str, at: str, notes: Sequence[str]
) -> SuggestionsOut:
    categories: list[CategoryOut] = []
    for i, category in enumerate(page.categories):
        ref = f"cat-{i + 1}"
        if ref not in verified:
            continue
        index = len(categories)
        products: list[ProductOut] = []
        for j, product in enumerate(category.products):
            if f"{ref}.prod-{j + 1}" not in verified:
                continue
            products.append(
                ProductOut(
                    vendor=product.vendor,
                    product=product.product,
                    name_certainty=product.name_certainty,
                    solution_kind=product.solution_kind,
                    deployment=product.deployment,
                    fit_line=product.fit_line,
                    watch_out=product.watch_out,
                    commonly_considered_for=list(product.commonly_considered_for),
                    pick_id=f"{index}.{len(products)}",
                )
            )
        categories.append(
            CategoryOut(
                category=category.category,
                why_relevant=category.why_relevant,
                driven_by=list(category.driven_by),
                products=products,
            )
        )
    return SuggestionsOut(
        categories=categories,
        basis="General Knowledge",
        verify_externally=True,
        knowledge_may_be_out_of_date=True,
        notes=list(notes),
        run_id=run_id,
        at=at,
    )


def read_suggestions(repository: Repository, initiative_id: str) -> SuggestionsOut | None:
    """The stored suggestions, or None when none were made (or the record cannot be read)."""
    try:
        raw = repository.read_records(initiative_id, RECORD_SUGGESTIONS)
    except RecordNotFound:
        return None
    try:
        return _SUGGESTIONS.validate_python(raw)
    except ValueError:
        return None


def build_suggest_pipeline(
    repository: Repository, store: DesignStore, clock: Clock, initiative_id: str
) -> PipelineDef:
    return PipelineDef(
        PIPELINE_SUGGEST,
        (
            StageDef(
                STAGE_SUGGESTING,
                lambda ctx: suggest_stage(ctx, repository, store, clock, initiative_id),
            ),
        ),
    )


__all__ = [
    "PROMPT_SUGGEST",
    "STAGE_SUGGESTING",
    "build_suggest_pipeline",
    "capability_rows",
    "findings_for",
    "read_suggestions",
]
