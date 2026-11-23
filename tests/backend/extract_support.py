"""Shared support for the tests of the extraction of roles, rules and RACI (M6b): reply builders in
the shapes of the three prompts' schemas, and a rig that runs the whole analysis on synthetic
documents first and then the extraction through the service the routes call. Synthetic data only; no
test here can reach the network."""

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ai.gateway import GatewayError, GatewayRequest
from ai.runs import RunRecord
from discover.extract_service import DiscoverExtract
from tests.backend.discover_support import DiscoverRig, ScriptedGateway, j
from tests.backend.test_discover_pipeline_full import U_QUICK, scripted
from tests.backend.test_discover_pipeline_steps import (
    U_APPROVAL,
    U_ISSUE,
    U_REQUEST,
    U_RETURN,
    U_SEGREGATION,
)

ST_REQUEST, ST_APPROVAL, ST_CHECK, ST_RETURN = "ST-01", "ST-02", "ST-03", "ST-04"
BORROWER, HEAD, KEEPER = "borrower", "department head", "store keeper"
AS_IS_UNITS = (U_REQUEST, U_APPROVAL, U_ISSUE, U_SEGREGATION, U_RETURN, U_QUICK)


def role_item(
    temp: str,
    name: str,
    tier_units: Sequence[str],
    *,
    tier: str = "core",
    aliases: Sequence[tuple[str, str]] = (),
    responsibilities: Sequence[tuple[str | None, str]] = (),
    authority: Sequence[str] = (),
    qualification: Sequence[str] = (),
    variants: Sequence[str] = (),
    hint: str | None = None,
) -> dict[str, Any]:
    return {
        "temp_id": temp,
        "name": name,
        "aliases": [{"text": text, "unit_id": unit} for text, unit in aliases],
        "tier": tier,
        "tier_unit_ids": list(tier_units),
        "variants": list(variants),
        "qualification_unit_ids": list(qualification),
        "authority_unit_ids": list(authority),
        "responsibilities": [{"heading": h, "unit_id": u} for h, u in responsibilities],
        "absent_items": [],
        "question_hint": hint,
    }


def sig_item(unit_id: str, role_name: str, basis: str = "Stated") -> dict[str, Any]:
    return {"unit_id": unit_id, "role_name": role_name, "basis": basis, "note": None}


def roles_reply(
    roles: Sequence[dict[str, Any]],
    signatures: Sequence[dict[str, Any]] = (),
    duplicates: Sequence[tuple[str, str, str]] = (),
    notes: Sequence[str] = (),
    flags: Sequence[dict[str, str]] = (),
) -> str:
    return j(
        {
            "roles": list(roles),
            "signature_lines": list(signatures),
            "possible_duplicates": [
                {"role_a": a, "role_b": b, "reason": reason} for a, b, reason in duplicates
            ],
            "notes": list(notes),
            "flags": list(flags),
        }
    )


def rule_item(
    temp: str,
    statement: str,
    units: Sequence[str],
    *,
    rule_type: str = "signature or approval",
    actors: Sequence[str] = (HEAD,),
    condition: str | None = None,
    variant: str | None = None,
    legal: bool = False,
    verify: bool = False,
    must: str = "Yes",
    criteria: Sequence[str] = ("check_or_approval",),
    words: Sequence[str] = ("approves",),
    reason: str | None = None,
) -> dict[str, Any]:
    return {
        "temp_id": temp,
        "statement": statement,
        "unit_ids": list(units),
        "type": rule_type,
        "other_reason": None,
        "actors": list(actors),
        "condition": condition,
        "variant": variant,
        "split_group": None,
        "legal_reference": legal,
        "verify_externally": verify,
        "must_have": {
            "value": must,
            "criteria": list(criteria),
            "trigger_words": list(words),
            "reason": reason,
        },
        "question_hint": None,
    }


def rules_reply(
    rules: Sequence[dict[str, Any]],
    not_a_rule: Sequence[tuple[str, str]] = (),
    notes: Sequence[str] = (),
    flags: Sequence[dict[str, str]] = (),
) -> str:
    return j(
        {
            "rules": list(rules),
            "not_a_rule": [{"unit_id": u, "reason": reason} for u, reason in not_a_rule],
            "notes": list(notes),
            "flags": list(flags),
        }
    )


def cell(
    role: str,
    letter: str,
    trigger: str,
    unit: str,
    *,
    tag: str | None = None,
    verb: str | None = None,
    confidence: str | None = None,
) -> dict[str, Any]:
    inferred = letter in ("C", "I")
    return {
        "role": role,
        "letter": letter,
        "tag": tag or ("Inferred" if inferred else "Stated"),
        "trigger_kind": trigger,
        "trigger_unit_id": unit,
        "verb": verb,
        "confidence": confidence or ("Medium" if inferred else None),
    }


def raci_row(step: str, cells: Sequence[dict[str, Any]], note: str | None = None) -> dict[str, Any]:
    return {"step_id": step, "cells": list(cells), "row_note": note, "question_hint": None}


def raci_reply(
    rows: Sequence[dict[str, Any]],
    notes: Sequence[str] = (),
    flags: Sequence[dict[str, str]] = (),
) -> str:
    return j({"rows": list(rows), "notes": list(notes), "flags": list(flags)})


# --- the good replies, in the words of the synthetic documents ---------------------------------


def good_roles() -> str:
    return roles_reply(
        [
            role_item("r-1", BORROWER, [U_REQUEST], responsibilities=[(None, U_RETURN)]),
            role_item("r-2", HEAD, [U_APPROVAL], authority=[U_APPROVAL]),
            role_item("r-3", KEEPER, [U_ISSUE], responsibilities=[("Issue", U_ISSUE)]),
        ]
    )


def good_rules() -> str:
    return rules_reply(
        [
            rule_item("br-1", "The department head approves the request.", [U_APPROVAL]),
            rule_item(
                "br-2",
                "The store keeper checks the item",
                [U_ISSUE],
                rule_type="control or check",
                actors=[KEEPER],
                must="No",
                criteria=[],
                words=[],
                reason="The sentence describes the step and gives no mandatory marker.",
            ),
        ],
        not_a_rule=[
            (U_REQUEST, "A description of the step."),
            (U_SEGREGATION, "Covered by the control on the issue step."),
            (U_RETURN, "A description of the step."),
            (U_QUICK, "A description of the step."),
        ],
    )


def good_raci() -> str:
    return raci_reply(
        [
            raci_row(ST_REQUEST, [cell(BORROWER, "R", "lane", U_REQUEST)]),
            raci_row(
                ST_APPROVAL,
                [
                    cell(HEAD, "R", "lane", U_APPROVAL),
                    cell(HEAD, "A", "accountability_wording", U_APPROVAL),
                ],
            ),
            raci_row(
                ST_CHECK,
                [
                    cell(KEEPER, "R", "lane", U_ISSUE),
                    cell(BORROWER, "I", "verb", U_ISSUE, verb="records", confidence="Low"),
                ],
            ),
            raci_row(ST_RETURN, [], note="No role stated in source"),
        ]
    )


UNIT_IDS = re.compile(r'"id":"(EU-[A-Za-z0-9.-]+)"')
STEP_IDS = re.compile(r'"id":"(ST-[0-9]+)"')


def smart_rules(request: GatewayRequest) -> str:
    """The rules reply for whichever units this call carries, so it does not matter how the work
    was cut into parts or which part is asked first."""
    units = list(dict.fromkeys(UNIT_IDS.findall(request.user_text)))
    rules: list[dict[str, Any]] = []
    others: list[tuple[str, str]] = []
    for unit in units:
        if unit == U_APPROVAL:
            rules.append(rule_item("br-1", "The department head approves the request.", [unit]))
        elif unit == U_ISSUE:
            rules.append(
                rule_item(
                    f"br-{len(rules) + 1}",
                    "The store keeper checks the item",
                    [unit],
                    rule_type="control or check",
                    actors=[KEEPER],
                    must="No",
                    criteria=[],
                    words=[],
                    reason="The sentence describes the step.",
                )
            )
        else:
            others.append((unit, "A description of the step."))
    for number, rule in enumerate(rules, start=1):
        rule["temp_id"] = f"br-{number}"
    return rules_reply(rules, not_a_rule=others)


def smart_raci(request: GatewayRequest) -> str:
    """The RACI reply for whichever steps this call carries."""
    wanted = set(STEP_IDS.findall(request.user_text.split("<steps>")[-1].split("</steps>")[0]))
    rows = [row for row in json.loads(good_raci())["rows"] if row["step_id"] in wanted]
    return j({"rows": rows, "notes": [], "flags": []})


def cut_off(request: GatewayRequest) -> str:
    raise GatewayError("truncated", "The reply was cut off at max_tokens (16000).")


class ExtractRig:
    """The synthetic analysis, completed, and the extraction service over the same repository."""

    def __init__(
        self,
        tmp_path: Path,
        *,
        roles: Sequence[str] | None = None,
        rules: Sequence[str] | None = None,
        raci: Sequence[str] | None = None,
        gateway: ScriptedGateway | None = None,
        concurrency: int = 1,
        prompt_dir: Path | None = None,
    ) -> None:
        gateway = gateway or ScriptedGateway()
        gateway.script("p08.extract_roles", *(roles if roles is not None else [good_roles()]))
        gateway.script("p08.extract_rules", *(rules if rules is not None else [good_rules()]))
        gateway.script("p08.assign_raci", *(raci if raci is not None else [good_raci()]))
        self.rig: DiscoverRig = scripted(tmp_path, gateway=gateway, prompt_dir=prompt_dir)
        self.gateway = gateway
        self.extract = DiscoverExtract(
            self.rig.repository,
            self.rig.runs,
            switch_on=False,
            concurrency=concurrency,
            ingest=self.rig.ingest,
            allow_list_path=self.rig.allow_list,
        )

    @property
    def id(self) -> str:
        return self.rig.id

    def analyse(self) -> RunRecord:
        run = self.rig.analyse()
        assert run.status == "completed", run.error
        return run

    def go(self) -> RunRecord:
        """The analysis, then the extraction, each run to its end."""
        self.analyse()
        return self.run_extract()

    def run_extract(self) -> RunRecord:
        started = self.extract.start(self.id)
        return self.rig.finish(started.run_id)

    def units(self, kind: str) -> list[Any]:
        return self.rig.store.units(self.id, kind)

    def completed(self) -> list[str]:
        return list(self.rig.store.read_state(self.id).completed)
