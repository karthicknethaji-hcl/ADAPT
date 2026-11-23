"""Dev-only: compare two versions of the p08.extract_rules prompt on the same units, live.

It reads the stored evidence units of one initiative (read-only), cuts a sample of the batches the
real rules stage would send (16 units each), sends each batch to the model once per prompt version
through the gateway, checks every reply with the same verifiers as the stage, and prints counts.
The full replies and the rules each version kept go to a file under data/reports/ (gitignored: they
hold the client's words). Nothing is written to the initiative. It is outside the gate and both
builds, and it makes live calls, so it needs LIVE_AI_ENABLED=true in the environment file.

    .venv\\Scripts\\python.exe scripts\\dev\\compare_rules_prompt.py --initiative ini-97062c2a \\
        --batches 6 --versions 2 3
"""

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND))

from ai.gateway import Gateway, GatewayError, GatewayRequest  # noqa: E402
from ai.prompt_loader import PromptLibrary, json_input  # noqa: E402
from ai.verifiers import parse_reply, schema_valid  # noqa: E402
from ai.verifiers.discover_roles import (  # noqa: E402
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
from ai.verifiers.findings import REJECT, Finding  # noqa: E402
from app import config  # noqa: E402
from app.config import load_settings  # noqa: E402
from discover.roles_replies import RulesReply  # noqa: E402
from discover.stage_rules import profile_rule_types  # noqa: E402

BATCH = 16
MAX_TOKENS = 20000
PROMPT_ID = "p08.extract_rules"
NOT_STATED = "Not stated in source"
ELLIPSES = ("…", "...")
OBLIGATION = re.compile(
    r"\b(shall|must|should|required|require|ensure|only|not permitted|not allowed|may not|"
    r"must not|need to|needs to|has to|have to|responsible for|to be|cannot|signature|sign|"
    r"approv\w*|maximum|minimum)\b",
    re.I,
)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def units_of(raw: Any) -> list[dict[str, Any]]:
    return list(raw if isinstance(raw, list) else raw.get("units", raw))


@dataclass
class Outcome:
    version: int
    batch: int
    proposed: int = 0
    not_a_rule: int = 0
    unaccounted: int = 0
    kept: list[dict[str, Any]] = field(default_factory=list)
    rejected: list[dict[str, Any]] = field(default_factory=list)
    reviews: Counter[str] = field(default_factory=Counter)
    rejections: Counter[str] = field(default_factory=Counter)
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0.0
    problem: str | None = None


def heuristic_faults(text: str, unit_words: int | None = None) -> list[str]:
    t = text.strip()
    faults = []
    if t.startswith(ELLIPSES):
        faults.append("leading ellipsis")
    if t.endswith(ELLIPSES):
        faults.append("trailing ellipsis")
    if t.endswith(":"):
        faults.append("ends with colon")
    if t[:1].islower():
        faults.append("starts lowercase")
    if len(t.split()) < 5:
        faults.append("under 5 words")
    if not OBLIGATION.search(t):
        faults.append("no obligation word")
    return faults


def run_one(
    gateway: Gateway,
    library: PromptLibrary,
    version: int,
    batch_number: int,
    units: Sequence[dict[str, Any]],
    sources_json: str,
    roles_json: str,
    role_names: Sequence[str],
) -> tuple[Outcome, str]:
    outcome = Outcome(version=version, batch=batch_number)
    prompt = library.load(PROMPT_ID, version)
    payload = json_input(
        [
            {
                "id": u["id"],
                "source_id": u["source_id"],
                "location": u["location"],
                "quote": u["excerpt"],
                "kind": u.get("statement_kind"),
                "subject": u.get("subject"),
                "variant": u.get("variant"),
                "legal_reference": bool(u.get("legal_reference")),
            }
            for u in units
        ]
    )
    rendered = library.render(
        prompt, {"sources_table": sources_json, "units_json": payload, "roles_json": roles_json}
    )
    request = GatewayRequest(
        task_kind=rendered.task_kind,
        stage="compare rules prompt",
        unit=f"batch {batch_number}",
        prompt_id=PROMPT_ID,
        prompt_version=version,
        user_text=rendered.text,
        max_tokens=MAX_TOKENS,
        output_schema=rendered.schema,
    )
    started = datetime.now(UTC)
    try:
        result = gateway.complete(request, run_id=f"compare/v{version}-b{batch_number}")
    except GatewayError as error:
        outcome.problem = f"{error.kind}: {error.message}"
        return outcome, ""
    outcome.seconds = (datetime.now(UTC) - started).total_seconds()
    outcome.tokens_in, outcome.tokens_out = result.input_tokens, result.output_tokens
    value, bad = parse_reply(result.text)
    if bad is not None:
        outcome.problem = f"not JSON: {bad.reason}"
        return outcome, result.text
    schema_findings = schema_valid(value, rendered.schema)
    if schema_findings:
        outcome.problem = f"schema: {schema_findings[0].reason}"
        return outcome, result.text
    page = RulesReply.model_validate(value)
    outcome.proposed = len(page.rules)
    outcome.not_a_rule = len(page.not_a_rule)
    by_id = {u["id"]: u for u in units}
    quotes = {uid: u["excerpt"] for uid, u in by_id.items()}
    legal = {uid: bool(u.get("legal_reference")) for uid, u in by_id.items()}
    # v3 does not state the two legal marks: they follow the cited units, as in the stage.
    derived = [any(legal.get(uid, False) for uid in r.unit_ids) for r in page.rules]
    claims = [
        RuleClaim(
            ref=f"br-{n}",
            statement=r.statement,
            unit_ids=r.unit_ids,
            rule_type=r.type,
            actors=r.actors,
            condition=r.condition,
            legal_reference=r.legal_reference if r.legal_reference is not None else flag,
            verify_externally=r.verify_externally if r.verify_externally is not None else flag,
            must_have=r.must_have.value,
            criteria=r.must_have.criteria,
            trigger_words=r.must_have.trigger_words,
            reason=r.must_have.reason,
        )
        for n, (r, flag) in enumerate(zip(page.rules, derived, strict=True), start=1)
    ]
    types = profile_rule_types(rendered.profile.text)
    findings: list[Finding] = []
    positions = {u["id"]: (u["source_id"], index) for index, u in enumerate(units)}
    findings += statement_is_substring_of_cited_unit(claims, quotes, positions)
    findings += statement_is_complete_rule(claims)
    findings += type_in_profile_list(claims, types)
    findings += must_have_has_criteria(claims)
    findings += trigger_words_in_unit(claims, quotes)
    findings += condition_in_unit(claims, quotes, positions)
    findings += actor_in_list(claims, list(role_names))
    stated = [c for c, r in zip(claims, page.rules, strict=True) if r.verify_externally is not None]
    if stated:
        findings += verify_externally_follows_unit(stated, legal)
    unknown = [uid for r in page.rules for uid in r.unit_ids if uid not in by_id]
    if unknown:
        outcome.problem = f"{len(unknown)} cited unit id(s) not in the batch"
    accounting = units_accounted(
        list(by_id), [r.unit_ids for r in page.rules], [i.unit_id for i in page.not_a_rule]
    )
    outcome.unaccounted = len(accounting)
    for finding in findings:
        if finding.action == REJECT:
            outcome.rejections[finding.verifier] += 1
        else:
            outcome.reviews[finding.verifier] += 1
    rejected_refs = {f.unit_ref for f in findings if f.action == REJECT}
    for claim in claims:
        row = {
            "statement": claim.statement,
            "unit_ids": list(claim.unit_ids),
            "type": claim.rule_type,
            "faults": heuristic_faults(claim.statement),
            "reasons": [f.reason for f in findings if f.unit_ref == claim.ref],
        }
        (outcome.rejected if claim.ref in rejected_refs else outcome.kept).append(row)
    return outcome, result.text


def summarise(version: int, outcomes: Sequence[Outcome]) -> Mapping[str, Any]:
    kept = [row for o in outcomes for row in o.kept]
    faults: Counter[str] = Counter()
    for row in kept:
        for fault in row["faults"]:
            faults[fault] += 1
    words = sorted(len(r["statement"].split()) for r in kept)
    return {
        "version": version,
        "batches": len(outcomes),
        "problems": [o.problem for o in outcomes if o.problem],
        "proposed": sum(o.proposed for o in outcomes),
        "rejected_by_checks": sum(len(o.rejected) for o in outcomes),
        "kept": len(kept),
        "not_a_rule": sum(o.not_a_rule for o in outcomes),
        "units_unaccounted": sum(o.unaccounted for o in outcomes),
        "kept_with_any_heuristic_fault": sum(1 for r in kept if r["faults"]),
        "kept_fault_kinds": dict(faults.most_common()),
        "kept_cites_more_than_one_unit": sum(1 for r in kept if len(r["unit_ids"]) > 1),
        "kept_median_words": words[len(words) // 2] if words else None,
        "rejections_by_check": dict(sum((o.rejections for o in outcomes), Counter()).most_common()),
        "review_flags_by_check": dict(sum((o.reviews for o in outcomes), Counter()).most_common()),
        "tokens_in": sum(o.tokens_in for o in outcomes),
        "tokens_out": sum(o.tokens_out for o in outcomes),
        "seconds_total": round(sum(o.seconds for o in outcomes)),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--initiative", required=True)
    parser.add_argument("--batches", type=int, default=6)
    parser.add_argument("--versions", type=int, nargs="+", default=[2, 3])
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=config.REPO_ROOT / "data",
        help="the data folder to read the initiative from (read-only); reports go to this checkout",
    )
    parser.add_argument(
        "--env-file", type=Path, default=config.ENV_FILE, help="the environment file with the key"
    )
    args = parser.parse_args()

    root = args.data_dir / "initiatives" / args.initiative
    sources = load_json(root / "records" / "sources.json")["sources"]
    as_is = {s["id"] for s in sources if s.get("role") == "As-Is"}
    units = [
        u
        for u in units_of(load_json(root / "units" / "evidence_unit.json"))
        if u["source_id"] in as_is
    ]
    roles = [r["label"] for r in units_of(load_json(root / "units" / "role.json"))]
    sources_json = json_input(
        [
            {
                "id": s["id"],
                "file": s.get("file_name", ""),
                "role": s["role"],
                "issue": "Not provided",
                "precedence": "Not provided",
            }
            for s in sources
            if s["role"] == "As-Is"
        ]
    )
    roles_json = json_input([{"name": name} for name in roles])
    batches = [units[i : i + BATCH] for i in range(0, len(units), BATCH)]
    step = max(1, len(batches) // args.batches)
    chosen = [(n, batches[n]) for n in range(0, len(batches), step)][: args.batches]
    print(
        f"{len(units)} As-Is units, {len(batches)} batches; sampling {[n + 1 for n, _ in chosen]}"
    )

    settings = load_settings(args.env_file)
    gateway = Gateway(settings)
    library = PromptLibrary(config.REPO_ROOT / "prompts")
    jobs = [(v, n, b) for v in args.versions for n, b in chosen]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(
            pool.map(
                lambda job: run_one(
                    gateway, library, job[0], job[1] + 1, job[2], sources_json, roles_json, roles
                ),
                jobs,
            )
        )
    by_version: dict[int, list[Outcome]] = {v: [] for v in args.versions}
    replies: dict[str, str] = {}
    for (version, number, _), (outcome, text) in zip(jobs, results, strict=True):
        by_version[version].append(outcome)
        replies[f"v{version}-b{number + 1}"] = text
    summaries = [summarise(v, by_version[v]) for v in args.versions]
    for summary in summaries:
        print(json.dumps(summary, indent=2))
    out = config.REPO_ROOT / "data" / "reports"
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = out / f"rules-prompt-compare-{stamp}.json"
    path.write_text(
        json.dumps(
            {
                "summaries": summaries,
                "outcomes": {
                    str(v): [
                        {
                            "batch": o.batch,
                            "problem": o.problem,
                            "kept": o.kept,
                            "rejected": o.rejected,
                        }
                        for o in by_version[v]
                    ]
                    for v in args.versions
                },
                "replies": replies,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Full result (holds client words, gitignored): {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
