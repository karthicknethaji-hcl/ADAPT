"""Recalculated checks for the acceptance report (change request 2026-11-24, second part).

Each check re-runs one of the product's own verifiers (backend/ai/verifiers) against what is STORED,
with the page text the product kept for each page. Nothing is estimated, interpolated or copied from
another initiative, and no model is called. A quote found on the page it cites is not thereby read
correctly: it only is not invented (spec 02 section 4.3, "Known limits"). The results are therefore
labelled "automated check", never "accuracy confirmed by a reviewer".

Returned dictionaries hold counts, unit IDs and page keys only, never document text.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from ai.verifiers.design_fitgap import (
    FitGapClaim,
    gap_type_matches_disposition,
    not_evidenced_cites_nothing,
    not_evidenced_has_question,
    trigger_words_in_unit,
    units_are_target_only,
    unsupported_has_explicit_quote,
    unsupported_trigger_is_negative,
)
from ai.verifiers.design_requirements import DraftClaim, statement_words_trace_to_rules
from ai.verifiers.text import quote_problem, words_ok

PAGE_NUMBER = re.compile(r"(\d+)")


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def page_texts(folder: Path) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], str]]:
    """Text and read mode of each page of each source and target document, as stored."""
    texts: dict[tuple[str, str], str] = {}
    modes: dict[tuple[str, str], str] = {}
    for name in ("page_text.json", "target_page_text.json"):
        for source, by_page in ((_read(folder / "records" / name) or {}).get("pages", {})).items():
            for number, page in by_page.items():
                lines = page.get("lines") or []
                texts[(source, str(number))] = " ".join(
                    str(line.get("text", "")) if isinstance(line, dict) else str(line)
                    for line in lines
                )
                modes[(source, str(number))] = str(page.get("mode") or "not recorded")
    return texts, modes


def _page_of(unit: Mapping[str, Any]) -> str | None:
    match = PAGE_NUMBER.search(str(unit.get("location", "")))
    return match.group(1) if match else None


def grounding(
    units: Mapping[str, Sequence[Mapping[str, Any]]],
    texts: Mapping[tuple[str, str], str],
    modes: Mapping[tuple[str, str], str],
) -> dict[str, Any]:
    """Is each stored quote on the page it cites? The product's own `quote_problem`, then its
    `words_ok` for a table cell whose columns were interleaved. A unit the verifiers rejected is
    left out of the count and counted on its own: it never reached the product's output.

    A quote too short to prove anything (under 10 characters once normalised) is counted as not
    proven, so the figure is never helped by it."""
    by_kind: dict[str, dict[str, Any]] = {}
    status: dict[str, str] = {}
    grounded_ids: set[str] = set()
    for kind, kind_units in sorted(units.items()):
        quoted = [
            u
            for u in kind_units
            if str(u.get("excerpt", "")).strip() and u.get("source_id") and _page_of(u)
        ]
        if not quoted:
            continue
        counts: Counter[str] = Counter()
        unproven: list[str] = []
        by_mode: Counter[str] = Counter()
        mode_total: Counter[str] = Counter()
        for unit in quoted:
            if unit.get("verification") == "rejected":
                counts["rejected_by_verifiers"] += 1
                continue
            key = (str(unit["source_id"]), str(_page_of(unit)))
            text = texts.get(key)
            mode = modes.get(key, "not recorded")
            mode_total[mode] += 1
            if text is None:
                outcome = "page_not_stored"
            elif quote_problem(str(unit["excerpt"]), text) is None:
                outcome = "exact"
            elif not words_ok(str(unit["excerpt"]), text, unit_ref=str(unit.get("id"))):
                outcome = "by_words"
            elif len(re.sub(r"\W", "", str(unit["excerpt"]))) < 10:
                outcome = "too_short"
            else:
                outcome = "not_found"
            counts[outcome] += 1
            status[str(unit.get("id"))] = outcome
            if outcome in ("exact", "by_words"):
                by_mode[mode] += 1
                grounded_ids.add(str(unit.get("id")))
            else:
                unproven.append(str(unit.get("id")))
        checked = sum(v for k, v in counts.items() if k != "rejected_by_verifiers")
        by_kind[kind] = {
            "units_with_a_quote": len(quoted),
            "checked": checked,
            "grounded": counts["exact"] + counts["by_words"],
            "exact": counts["exact"],
            "by_words": counts["by_words"],
            "too_short": counts["too_short"],
            "not_found": counts["not_found"],
            "page_not_stored": counts["page_not_stored"],
            "rejected_by_verifiers": counts["rejected_by_verifiers"],
            "unproven_ids": sorted(unproven),
            "grounded_by_page_mode": dict(sorted(by_mode.items())),
            "checked_by_page_mode": dict(sorted(mode_total.items())),
        }
    return {"by_kind": by_kind, "unit_status": status, "grounded_ids": sorted(grounded_ids)}


def safety_critical(rules: Sequence[Mapping[str, Any]]) -> list[str]:
    """Rule units whose stored Must-Have criteria include safety_critical (assumption A2)."""
    return sorted(
        str(r["id"])
        for r in rules
        if "safety_critical" in ((r.get("must_have") or {}).get("criteria") or [])
        and r.get("verification") != "rejected"
    )


def requirement_chain(
    units: Mapping[str, Sequence[Mapping[str, Any]]],
    ground: Mapping[str, Any],
) -> dict[str, Any]:
    """Per requirement: does it pass every stored check from the source page to the target line?

    1. its linked rule exists and the rule's evidence units exist (the trace back);
    2. the rule's quote is on the page it cites;
    3. the "Needed" statement adds no number or name its rules lack (DSV-21, the draft verifier);
    4. its fit-gap line passes the fit-gap verifiers: it cites target units only, the cited words
       are words of those units, Unsupported carries a negative quote, Not Evidenced cites nothing
       and carries a question (DSV-22).
    Also counted, and not part of the pass: whether a process step stands on the same page
    (alignment with the process map; a rule on a page with no step is not wrong)."""
    rules = {str(r["id"]): r for r in units.get("rule", [])}
    evidence_ids = {str(u["id"]) for u in units.get("evidence_unit", [])}
    target_units = {str(u["id"]): u for u in units.get("target_unit", [])}
    grounded = set(ground.get("grounded_ids", []))
    role_names = {str(u["id"]): str(u.get("label", "")) for u in units.get("role", [])}
    step_pages: set[tuple[str, str]] = set()
    by_id = {str(u["id"]): u for u in units.get("evidence_unit", [])}
    for step in units.get("process_step", []):
        for unit_id in step.get("unit_ids", []):
            unit = by_id.get(str(unit_id))
            if unit and _page_of(unit):
                step_pages.add((str(unit.get("source_id")), str(_page_of(unit))))

    requirements = [r for r in units.get("requirement", [])]
    failures: dict[str, list[str]] = {}
    on_a_step_page = 0
    claims: list[FitGapClaim] = []
    drafts: list[DraftClaim] = []
    rule_texts: dict[str, str] = {}
    for req in requirements:
        rid = str(req["id"])
        rule_ids = [str(link["id"]) for link in req.get("links", []) if link.get("kind") == "rule"]
        missing: list[str] = failures.setdefault(rid, [])
        if not rule_ids or any(rule_id not in rules for rule_id in rule_ids):
            missing.append("trace: no stored rule behind it")
        for rule_id in rule_ids:
            rule = rules.get(rule_id)
            if rule is None:
                continue
            # The text the product gave the statement check: label, quote, actor names, condition.
            rule_texts[rule_id] = " ".join(
                [
                    str(rule.get("label", "")),
                    str(rule.get("excerpt", "")),
                    *(role_names.get(str(a), str(a)) for a in rule.get("actors") or []),
                    str(rule.get("condition") or ""),
                ]
            )
            if not rule.get("unit_ids") or any(
                str(u) not in evidence_ids for u in rule["unit_ids"]
            ):
                missing.append("trace: a rule's evidence unit is not stored")
            if rule_id not in grounded:
                missing.append("quote: the rule's words are not proven on its cited page")
            if (str(rule.get("source_id")), str(_page_of(rule))) in step_pages:
                on_a_step_page += 1
                break
        needed = (req.get("needed") or {}).get("text")
        drafts.append(DraftClaim(rid, rule_ids, str(needed or ""), None))
        fit = req.get("fit_gap") or {}
        if fit.get("disposition"):
            claims.append(
                FitGapClaim(
                    rid,
                    rid,
                    str(fit["disposition"]),
                    str(fit.get("gap_type") or "None"),
                    [str(t) for t in fit.get("target_unit_ids", [])],
                    [str(w) for w in fit.get("trigger_words", [])],
                    fit.get("question_to_ask"),
                    bool(fit.get("search_partial")),
                )
            )
        else:
            missing.append("fit-gap: no disposition stored")
    quotes = {unit_id: str(unit.get("excerpt", "")) for unit_id, unit in target_units.items()}
    findings = [
        *statement_words_trace_to_rules([d for d in drafts if d.statement], rule_texts),
        *units_are_target_only(claims, set(target_units)),
        *trigger_words_in_unit(claims, quotes),
        *unsupported_has_explicit_quote(claims),
        *unsupported_trigger_is_negative(claims, quotes),
        *not_evidenced_cites_nothing(claims),
        *not_evidenced_has_question(claims),
        *gap_type_matches_disposition(claims),
    ]
    for finding in findings:
        failures.setdefault(str(finding.unit_ref), []).append(
            f"{finding.verifier}: {finding.reason}"
        )
    for draft in drafts:
        if not draft.statement:
            failures.setdefault(draft.ref, []).append("needed: no restated statement stored")
    failed = {rid: why for rid, why in failures.items() if why}
    passed = len(requirements) - len(failed)
    rules_traced = [
        str(link["id"])
        for req in requirements
        for link in req.get("links", [])
        if link.get("kind") == "rule"
    ]
    return {
        "requirements": len(requirements),
        "passed_every_check": passed,
        "failed": {rid: sorted(set(why)) for rid, why in sorted(failed.items())},
        "on_a_page_with_a_process_step": on_a_step_page,
        "rules_behind_requirements": len(set(rules_traced)),
        "dispositions": dict(sorted(Counter(c.disposition for c in claims).items())),
    }
