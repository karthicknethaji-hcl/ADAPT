"""Verifiers of the requirement text and of the target suggestions (spec 06 DSV-03, DSV-08, DSV-21;
prompts p10.draft_requirements, p09.suggest_targets and p12.refine_fitgap). Pure: they read what
they
are given and return findings.

Definitions that no spec gives, taken here and marked [P] (M7 amendment F):

- [P] `statement_words_trace_to_rules`: the statement follows the form "The process requires that
  ..." and adds nothing the rules behind it do not hold: every number in it, and every word that
  starts with a capital letter after the first word (an actor or a name), is found in the words of
  those rules (their statement, quote, actors and condition). The capital-letter test and the form
  are ENGLISH ONLY. On text in another language the form is not found, so the line is rejected and
  its Needed text stays "Not recorded"; nothing crashes and nothing is dropped silently.
- [P] `scope_scan`: the statement holds no excluded term and does not name the chosen target: its
  vendor and its product are words the statement may not use (DSV-21: no target or tool wording).
- [P] `rules_accounted`: every rule sent is in exactly one requirement or is listed as excluded with
  a reason; no rule is in two.
- [P] `no_silent_merge`: a requirement that rests on more than one rule says why it combined them.
  (Whether a combination is applied is not a verifier's decision: M7 does not merge, Q2.)
- [P] `product_order_is_alphabetical`: within a category, products with a name are in the order of
  vendor and then product, ignoring case; a category-only entry comes last.

A finding names the line and the rule, never the document's text.
"""

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from ai.verifiers.findings import Finding
from ai.verifiers.terms import DEFAULT_FORBIDDEN_TERMS, forbidden_terms_absent
from ai.verifiers.text import norm

FORM: Final = "The process requires that"
NOT_STATED_PHRASE: Final = "an actor not stated in source"
_WORD: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’\-]*")
_NUMBER: Final = re.compile(r"[0-9]+(?:[.,][0-9]+)*")


@dataclass(frozen=True, slots=True)
class DraftClaim:
    """One requirement of a reply."""

    ref: str
    rule_ids: Sequence[str]
    statement: str
    merge_reason: str | None


def rules_accounted(
    claims: Sequence[DraftClaim], excluded: Collection[str], rule_ids: Collection[str]
) -> list[Finding]:
    """Every rule is in exactly one requirement or is excluded. A rule missing or twice is named by
    its own id; a rule in two requirements is also named on the second."""
    found: list[Finding] = []
    seen: dict[str, str] = {}
    for claim in claims:
        for rule in claim.rule_ids:
            if rule in seen:
                found.append(
                    Finding("rules_accounted", "a rule is in more than one requirement", claim.ref)
                )
            seen.setdefault(rule, claim.ref)
    for rule in sorted(set(rule_ids) - set(seen) - set(excluded)):
        found.append(Finding("rules_accounted", "a rule is in no requirement", rule))
    for rule in sorted(set(excluded) & set(seen)):
        found.append(
            Finding("rules_accounted", "a rule is both in a requirement and excluded", rule)
        )
    return found


def no_silent_merge(claims: Sequence[DraftClaim]) -> list[Finding]:
    """A requirement that combines rules says why."""
    return [
        Finding("no_silent_merge", "rules were combined without a reason", claim.ref)
        for claim in claims
        if len(set(claim.rule_ids)) > 1 and not (claim.merge_reason or "").strip()
    ]


def scope_scan(
    texts: Mapping[str, str],
    *,
    terms: Sequence[str] = DEFAULT_FORBIDDEN_TERMS,
    target_words: Sequence[str] = (),
) -> list[Finding]:
    """No excluded term, and no word of the chosen target's name, in the text the model wrote."""
    wanted = [*terms, *(word for word in target_words if len(word.strip()) >= 3)]
    return [
        Finding("scope_scan", finding.reason, finding.unit_ref)
        for finding in forbidden_terms_absent(texts, wanted)
    ]


def _allowed_numbers(text: str) -> set[str]:
    return {match.group(0) for match in _NUMBER.finditer(text)}


def statement_words_trace_to_rules(
    claims: Sequence[DraftClaim], rule_texts: Mapping[str, str]
) -> list[Finding]:
    """The statement follows the form and adds no number or named actor the rules lack [P]."""
    found: list[Finding] = []
    for claim in claims:
        statement = " ".join(claim.statement.split())
        if not statement.lower().startswith(FORM.lower()):
            found.append(
                Finding(
                    "statement_words_trace_to_rules",
                    f"the statement does not follow the form “{FORM} ...”",
                    claim.ref,
                )
            )
            continue
        source = " ".join(rule_texts.get(rule, "") for rule in claim.rule_ids)
        haystack = norm(source)
        added: list[str] = [
            number
            for number in _allowed_numbers(statement)
            if number not in _allowed_numbers(source)
        ]
        body = statement[len(FORM) :]
        body = re.sub(re.escape(NOT_STATED_PHRASE), "", body, flags=re.IGNORECASE)
        for word in _WORD.findall(body):
            if word[0].isupper() and norm(word) and norm(word) not in haystack:
                added.append(word)
        if added:
            found.append(
                Finding(
                    "statement_words_trace_to_rules",
                    "the statement adds a number or a name the rules do not hold",
                    claim.ref,
                )
            )
    return found


# --- p09.suggest_targets -----------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ProductClaim:
    ref: str
    vendor: str | None
    product: str | None
    name_certainty: str


def driven_by_keys_exist(
    categories: Sequence[tuple[str, Sequence[str]]], keys: Collection[str]
) -> list[Finding]:
    """Every finding key a category says it rests on is one the system gave (DIS-36)."""
    return [
        Finding("driven_by_keys_exist", "a category rests on a finding that was not given", ref)
        for ref, driven in categories
        if not driven or any(key not in keys for key in driven)
    ]


def vendor_and_product_together(products: Sequence[ProductClaim]) -> list[Finding]:
    """A product has a vendor and a product name, or neither."""
    return [
        Finding("vendor_and_product_together", "only one of vendor and product is given", p.ref)
        for p in products
        if bool((p.vendor or "").strip()) != bool((p.product or "").strip())
    ]


def unsure_products_are_category_only(products: Sequence[ProductClaim]) -> list[Finding]:
    """A product the model is unsure exists is listed as a category: no vendor and no product. A
    named product is "Confident this exists"."""
    found: list[Finding] = []
    for p in products:
        named = bool((p.vendor or "").strip() or (p.product or "").strip())
        if p.name_certainty == "Unsure" and named:
            found.append(
                Finding("unsure_products_are_category_only", "an unsure product is named", p.ref)
            )
        if p.name_certainty != "Unsure" and not named:
            found.append(
                Finding(
                    "unsure_products_are_category_only",
                    "a product said to exist has no name",
                    p.ref,
                )
            )
    return found


def product_order_is_alphabetical(
    categories: Sequence[tuple[str, Sequence[ProductClaim]]],
) -> list[Finding]:
    """Within a category: named products by vendor then product, category-only entries last [P]."""
    found: list[Finding] = []
    for ref, products in categories:
        named = [p for p in products if (p.vendor or "").strip() and (p.product or "").strip()]
        keys = [((p.vendor or "").casefold(), (p.product or "").casefold()) for p in named]
        unnamed_first = any(
            not ((p.vendor or "").strip() and (p.product or "").strip())
            and any(q is not p and q in named for q in products[products.index(p) + 1 :])
            for p in products
        )
        if keys != sorted(keys) or unnamed_first:
            found.append(
                Finding(
                    "product_order_is_alphabetical",
                    "the products are not in order of vendor and product",
                    ref,
                )
            )
    return found


__all__ = [
    "FORM",
    "NOT_STATED_PHRASE",
    "DraftClaim",
    "ProductClaim",
    "driven_by_keys_exist",
    "no_silent_merge",
    "product_order_is_alphabetical",
    "rules_accounted",
    "scope_scan",
    "statement_words_trace_to_rules",
    "unsure_products_are_category_only",
    "vendor_and_product_together",
]
