"""Stage 1 of the extraction run, "Finding the roles" (M6b; spec 05 DIS-20, DIS-24, DIS-26; prompt
p08.extract_roles).

The As-Is evidence units go to the model in parts, each with the names of the lanes (23 Nov 2026:
one call over about 1,600 units wanted more than the 32,000 tokens a reply may have, because every
role cites each unit that supports it, and a cut-off cannot be retried). A few parts are asked at
once through the batch engine, and a part that is cut off is split in two. The reply of a part is
checked as a whole (schema, a temporary id used twice, an excluded term) and asked again, up to
three asks in all. The replies are joined into one by code (`roles_merge.py`: the same role only
when the name is the same), and nothing is stored until every part is back.
Then each role and each signature line is checked on its own: one that fails is rejected and
listed in the run's result, never repaired, never stored.

What is stored for a verified role: the role itself (`role`, RL-01 ...), each responsibility it
cites (`responsibility`), each authority statement (`authority`), and each signature line that
names it (`signature_line`, SG-01 ...). Every one of them points at the evidence unit it rests on,
and carries that unit's source and location.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from pydantic import JsonValue

from ai.prompt_loader import RenderedPrompt, json_input
from ai.runs import RunContext, RunFailed
from ai.runs.context import ParsedReply
from ai.verifiers import id_resolves, norm, units_are_as_is_sources_only
from ai.verifiers.discover_roles import (
    RoleClaim,
    SignatureClaim,
    no_silent_merge,
    role_named_in_unit,
    signature_unit_is_field,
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
from discover.batching import BatchEngine, Task
from discover.extract_work import (
    KIND_AUTHORITY,
    KIND_RESPONSIBILITY,
    KIND_ROLE,
    KIND_SIGNATURE,
    MAX_TOKENS_ROLES,
    PROMPT_ROLES,
    ROLES_BATCH_UNITS,
    ROLES_FLOOR,
    ExtractWork,
    created_by,
)
from discover.prompt_inputs import check_size, sources_table, statement_kind, units_json
from discover.replies import Flag
from discover.roles_merge import merge_role_replies
from discover.roles_replies import RoleItem, RolesReply, SignatureItem
from discover.work import Environment
from repository.models import Unit


def _cited(role: RoleItem) -> list[str]:
    ids = [*role.tier_unit_ids, *role.qualification_unit_ids, *role.authority_unit_ids]
    ids.extend(item.unit_id for item in role.responsibilities)
    ids.extend(alias.unit_id for alias in role.aliases)
    return list(dict.fromkeys(ids))


def _reply_checks(reply: ParsedReply, rendered: RenderedPrompt) -> RolesReply:
    page = parsed(RolesReply, reply)
    duplicates = temp_ids_unique([role.temp_id for role in page.roles])
    if duplicates:
        raise ReplyProblem("temp_ids_unique", duplicates[0].reason)
    texts = {f"note {n}": note for n, note in enumerate(page.notes, start=1)}
    for n, role in enumerate(page.roles, start=1):
        if role.question_hint:
            texts[f"role {n} question hint"] = role.question_hint
        for m, item in enumerate(role.absent_items, start=1):
            texts[f"role {n} absent item {m}"] = item
    for n, line in enumerate(page.signature_lines, start=1):
        if line.note:
            texts[f"signature line {n} note"] = line.note
    for n, duplicate in enumerate(page.possible_duplicates, start=1):
        texts[f"possible duplicate {n} reason"] = duplicate.reason
    problem = excluded_terms_problem(texts, rendered.forbidden_terms)
    if problem is not None:
        raise problem
    return page


def _evidence_of(unit: Unit | None) -> tuple[str, str, str]:
    """source, location and quote of the unit a stored item rests on."""
    if unit is None:
        return "Not stated in source", "Not stated in source", "Not stated in source"
    return unit.source_id, unit.location, unit.excerpt


def _findings_for(findings: Sequence[Finding], ref: str) -> list[Finding]:
    return [finding for finding in findings if finding.unit_ref == ref]


def _cited_pairs(role_refs: Sequence[str], roles: Sequence[RoleItem]) -> list[tuple[str, str]]:
    return [
        (ref, unit) for ref, role in zip(role_refs, roles, strict=True) for unit in _cited(role)
    ]


def _aliases(role: RoleItem) -> list[JsonValue]:
    return [{"text": alias.text, "unit_id": alias.unit_id} for alias in role.aliases]


def _unit_refs(unit_ids: Sequence[str], by_id: Mapping[str, Unit]) -> list[JsonValue]:
    return [
        {
            "unit_id": unit_id,
            "source_id": by_id[unit_id].source_id,
            "location": by_id[unit_id].location,
        }
        for unit_id in unit_ids
        if unit_id in by_id
    ]


def _role_unit(
    role_id: str,
    role: RoleItem,
    ref: str,
    findings: Sequence[Finding],
    by_id: Mapping[str, Unit],
    duplicates: Sequence[tuple[str, str]],
    run_id: str,
    made: str,
) -> Unit:
    cited = [by_id[unit_id] for unit_id in _cited(role) if unit_id in by_id]
    first = by_id.get(role.tier_unit_ids[0]) if role.tier_unit_ids else None
    source_id, location, quote = _evidence_of(first)
    return live_unit(
        unit_id=role_id,
        kind=KIND_ROLE,
        label=role.name,
        source_id=source_id,
        location=location,
        excerpt=quote,
        basis="Stated",
        confidence=rule_confidence_of(cited),
        verification=step_verification(findings, cited),
        flags=flags_of(findings),
        created_by=made,
        extra={
            "tier": role.tier,
            "aliases": _aliases(role),
            "variants": list(role.variants),
            "tier_units": _unit_refs(role.tier_unit_ids, by_id),
            "qualification": _unit_refs(role.qualification_unit_ids, by_id),
            "unit_ids": [unit.id for unit in cited],
            "absent_items": list(role.absent_items),
            "question_hint": role.question_hint,
            "possible_duplicates": [
                {"role": other, "reason": reason} for other, reason in duplicates
            ],
            "confidence_source": "rule",
            "temp_id": ref,
            "run_id": run_id,
        },
    )


def _detail_units(
    role_id: str,
    role: RoleItem,
    by_id: Mapping[str, Unit],
    run_id: str,
    made: str,
) -> tuple[list[Unit], list[Unit]]:
    """The responsibility and authority units of a verified role."""
    responsibilities: list[Unit] = []
    for number, item in enumerate(role.responsibilities, start=1):
        cited = by_id.get(item.unit_id)
        if cited is None:
            continue
        responsibilities.append(
            live_unit(
                unit_id=f"{role_id}.RESP-{number}",
                kind=KIND_RESPONSIBILITY,
                label=cited.excerpt,
                source_id=cited.source_id,
                location=cited.location,
                excerpt=cited.excerpt,
                basis="Stated",
                confidence=rule_confidence_of([cited]),
                verification=step_verification([], [cited]),
                flags=[],
                created_by=made,
                extra={
                    "role_id": role_id,
                    "heading": item.heading,
                    "unit_id": cited.id,
                    "confidence_source": "rule",
                    "run_id": run_id,
                },
            )
        )
    authorities: list[Unit] = []
    for number, unit_id in enumerate(role.authority_unit_ids, start=1):
        cited = by_id.get(unit_id)
        if cited is None:
            continue
        authorities.append(
            live_unit(
                unit_id=f"{role_id}.AUTH-{number}",
                kind=KIND_AUTHORITY,
                label=cited.excerpt,
                source_id=cited.source_id,
                location=cited.location,
                excerpt=cited.excerpt,
                basis="Stated",
                confidence=rule_confidence_of([cited]),
                verification=step_verification([], [cited]),
                flags=[],
                created_by=made,
                extra={
                    "role_id": role_id,
                    "unit_id": cited.id,
                    "variants": [],
                    "confidence_source": "rule",
                    "run_id": run_id,
                },
            )
        )
    return responsibilities, authorities


def _signature_unit(
    sig_id: str,
    line: SignatureItem,
    role_id: str,
    ref: str,
    findings: Sequence[Finding],
    cited: Unit,
    run_id: str,
    made: str,
) -> Unit:
    return live_unit(
        unit_id=sig_id,
        kind=KIND_SIGNATURE,
        label=cited.excerpt,
        source_id=cited.source_id,
        location=cited.location,
        excerpt=cited.excerpt,
        basis=line.basis,
        confidence=rule_confidence_of([cited]),
        verification=step_verification(findings, [cited]),
        flags=flags_of(findings),
        created_by=made,
        extra={
            "role_id": role_id,
            "unit_id": cited.id,
            "variant": (cited.model_extra or {}).get("variant"),
            "note": line.note,
            "confidence_source": "rule",
            "temp_id": ref,
            "run_id": run_id,
        },
    )


def _duplicates_of(page: RolesReply) -> dict[str, list[tuple[str, str]]]:
    """The possible duplicates whose two roles are both in the reply's list. A note that names a
    role that is not there is listed on the run (a review) and not stored."""
    found: dict[str, list[tuple[str, str]]] = {}
    listed = {norm(role.name) for role in page.roles}
    for item in page.possible_duplicates:
        if norm(item.role_a) not in listed or norm(item.role_b) not in listed:
            continue
        found.setdefault(norm(item.role_a), []).append((item.role_b, item.reason))
        found.setdefault(norm(item.role_b), []).append((item.role_a, item.reason))
    return found


def _embedded(flags: Sequence[Flag]) -> int:
    return len(flags)


@dataclass(frozen=True)
class _Part:
    """The reply of one call, checked as a whole, with the prompt it was made from."""

    rendered: RenderedPrompt
    page: RolesReply


def _ask_part(
    ctx: RunContext,
    env: Environment,
    work: ExtractWork,
    units: Sequence[Unit],
    table: str,
    lanes_json: str,
    label: str,
) -> _Part:
    """One call (on a worker thread) for one part of the units. It stores nothing; a reply that is
    cut off or fails its checks raises RunFailed and the engine splits the part."""
    payload = units_json(units, with_variant=True)
    check_size("the roles", payload, table, lanes_json)
    rendered = ctx.render(
        PROMPT_ROLES,
        {"sources_table": table, "units_json": payload, "lanes_json": lanes_json},
    )
    failed: list[FailedAsk] = []
    try:
        _, page = ask(
            ctx,
            rendered,
            max_tokens=MAX_TOKENS_ROLES,
            max_tokens_ceiling=None,  # a cut-off is split by the engine, not asked again bigger
            unit=label,
            items_key="roles",
            check=lambda reply: _reply_checks(reply, rendered),
            failed=failed,
        )
    except AskFailed as error:
        work.record_failures(failed)
        raise run_failure(PROMPT_ROLES, error) from None
    work.record_failures(failed)
    return _Part(rendered, page)


class _Parts:
    """The units of the stage as tasks for the batch engine, and what came back."""

    def __init__(
        self,
        ctx: RunContext,
        env: Environment,
        work: ExtractWork,
        units: Sequence[Unit],
        table: str,
        lanes_json: str,
    ) -> None:
        self._ctx, self._env, self._work = ctx, env, work
        self._table, self._lanes_json = table, lanes_json
        self._units = list(units)
        self._parts: dict[int, _Part] = {}
        self.not_processed = 0
        #: The last reply that did not pass its checks, so the failure can name the rule.
        self.rejected: RunFailed | None = None
        self._errors: dict[str, RunFailed] = {}

    def tasks(self) -> list[Task]:
        size = ROLES_BATCH_UNITS
        # A document with no unit still makes the one call, as it did before parts.
        starts = range(0, len(self._units), size) if self._units else [0]
        return [self._task(start, self._units[start : start + size]) for start in starts]

    def _task(self, start: int, units: Sequence[Unit]) -> Task:
        label = f"roles, units {start + 1} to {start + len(units)}"

        def split() -> tuple[Task, Task] | None:
            if len(units) <= ROLES_FLOOR:
                return None
            middle = len(units) // 2
            return self._task(start, units[:middle]), self._task(start + middle, units[middle:])

        return Task(
            label=label,
            size=max(1, len(units)),
            run=lambda: self._run(units, label),
            commit=lambda result: self._keep(start, result),
            split=split,
            give_up=lambda reason: self._give_up(units, label),
        )

    def _run(self, units: Sequence[Unit], label: str) -> _Part:
        try:
            return _ask_part(
                self._ctx, self._env, self._work, units, self._table, self._lanes_json, label
            )
        except RunFailed as error:
            if error.kind == "reply_rejected":
                self._errors[label] = error
            raise

    def _keep(self, start: int, result: object) -> None:
        assert isinstance(result, _Part)
        self._parts[start] = result

    def _give_up(self, units: Sequence[Unit], label: str) -> None:
        self.not_processed += max(1, len(units))
        # Name the rule of a part that was GIVEN UP, not of one that a split recovered.
        if self.rejected is None:
            self.rejected = self._errors.get(label)

    def joined(self) -> tuple[RenderedPrompt, RolesReply]:
        """The prompt of the first part and one reply for all of them, in the order of the units."""
        ordered = [self._parts[start] for start in sorted(self._parts)]
        if len(ordered) == 1:  # one call: its reply is used as it came, as before parts
            return ordered[0].rendered, ordered[0].page
        return ordered[0].rendered, merge_role_replies([part.page for part in ordered])


def ask_roles(
    ctx: RunContext,
    env: Environment,
    work: ExtractWork,
    units: Sequence[Unit],
    lane_names: Sequence[str],
) -> tuple[RenderedPrompt, RolesReply, dict[str, JsonValue]]:
    """Ask for the roles of the units, in parts, and join the replies. Returns the prompt (for the
    accounting), the joined reply and what the batching did, for the run record. Stores nothing.
    Raises RunFailed (retryable) when a part could not be done."""
    table = sources_table(env.sources, as_is_only=True)
    lanes_json = json_input([{"name": name} for name in lane_names])
    parts = _Parts(ctx, env, work, units, table, lanes_json)
    report = BatchEngine(ctx, concurrency=env.concurrency).run(parts.tasks())
    if parts.not_processed:
        if parts.rejected is not None:  # name the rule the reply broke, as one call did
            raise parts.rejected
        raise RunFailed(
            "roles_not_processed",
            f"{parts.not_processed} source line(s) could not be read for the roles, even after "
            "the parts were split as far as they go. Nothing from this stage was kept. Retry asks "
            "again.",
            retryable=True,
        )
    rendered, page = parts.joined()
    batching: dict[str, JsonValue] = {
        "calls": report.calls,
        "splits": report.splits,
        "retries": report.retries,
    }
    return rendered, page, batching


def find_roles(ctx: RunContext, env: Environment, work: ExtractWork) -> None:
    """Stores the roles, their responsibilities and authority statements, and the signature lines
    that passed their checks."""
    units = work.units
    by_id: dict[str, Unit] = {unit.id: unit for unit in units}
    lanes = env.store.read_lanes(env.initiative_id)
    lane_names = (
        [lane.name for lane in lanes.lanes if lane.verification == "verified"] if lanes else []
    )
    rendered, page, batching = ask_roles(ctx, env, work, units, lane_names)
    work.sections["roles_batching"] = batching

    role_refs = [role.temp_id for role in page.roles]
    sig_refs = [f"sig-{n}" for n in range(1, len(page.signature_lines) + 1)]
    claims = [
        RoleClaim(ref, role.name, [alias.text for alias in role.aliases], _cited(role))
        for ref, role in zip(role_refs, page.roles, strict=True)
    ]
    quotes = {unit.id: unit.excerpt for unit in units}
    kinds = {unit.id: statement_kind(unit) for unit in units}
    run = VerifierRun()
    run.run(
        id_resolves,
        [
            *_cited_pairs(role_refs, page.roles),
            *((r, line.unit_id) for r, line in zip(sig_refs, page.signature_lines, strict=True)),
        ],
        set(by_id),
        what="unit",
    )
    run.run(
        id_resolves,
        [(r, line.role_name) for r, line in zip(sig_refs, page.signature_lines, strict=True)],
        {role.name for role in page.roles},
        what="role",
    )
    run.run(
        units_are_as_is_sources_only,
        [
            *_cited_pairs(role_refs, page.roles),
            *((r, line.unit_id) for r, line in zip(sig_refs, page.signature_lines, strict=True)),
        ],
        {unit.id: unit.source_id for unit in units},
        env.roles,
    )
    run.run(role_named_in_unit, claims, quotes)
    run.run(
        signature_unit_is_field,
        [
            SignatureClaim(r, line.unit_id)
            for r, line in zip(sig_refs, page.signature_lines, strict=True)
        ],
        kinds,
    )
    run.run(
        no_silent_merge,
        claims,
        [(item.role_a, item.role_b) for item in page.possible_duplicates],
    )
    verified = set(ctx.account(rendered, [*role_refs, *sig_refs], run.findings, ran=run.names))

    made = created_by(PROMPT_ROLES, rendered.version)
    duplicates = _duplicates_of(page)
    roles: list[Unit] = []
    responsibilities: list[Unit] = []
    authorities: list[Unit] = []
    id_of: dict[str, str] = {}
    rejected_roles: list[JsonValue] = []
    for number, (ref, role) in enumerate(zip(role_refs, page.roles, strict=True), start=1):
        role_id = f"RL-{number:02d}"
        if ref not in verified:
            reasons = [f.reason for f in _findings_for(run.findings, ref) if rejected([f])]
            rejected_roles.append({"temp_id": ref, "id": role_id, "reasons": list(reasons)})
            continue
        id_of[norm(role.name)] = role_id
        found = _findings_for(run.findings, ref)
        roles.append(
            _role_unit(
                role_id,
                role,
                ref,
                found,
                by_id,
                duplicates.get(norm(role.name), []),
                ctx.run_id,
                made,
            )
        )
        resp, auth = _detail_units(role_id, role, by_id, ctx.run_id, made)
        responsibilities.extend(resp)
        authorities.extend(auth)
    signatures: list[Unit] = []
    rejected_lines: list[JsonValue] = []
    for number, (ref, line) in enumerate(zip(sig_refs, page.signature_lines, strict=True), start=1):
        sig_id = f"SG-{number:02d}"
        owner = id_of.get(norm(line.role_name))
        cited = by_id.get(line.unit_id)
        if ref not in verified or owner is None or cited is None:
            reasons = [f.reason for f in _findings_for(run.findings, ref) if rejected([f])]
            rejected_lines.append({"temp_id": ref, "id": sig_id, "reasons": list(reasons)})
            continue
        signatures.append(
            _signature_unit(
                sig_id,
                line,
                owner,
                ref,
                _findings_for(run.findings, ref),
                cited,
                ctx.run_id,
                made,
            )
        )
    if not roles:
        # Nothing was kept, and the stage is not marked finished: the rules and the letters rest on
        # the roles, so a run with none ends here, says so, and Retry asks again.
        work.sections["roles"] = {
            "proposed": len(role_refs) + len(sig_refs),
            "verified": len(verified),
            "rejected": len(role_refs) + len(sig_refs) - len(verified),
            "stored_roles": 0,
            "rejected_roles": rejected_roles,
        }
        work.keep(ctx)
        raise RunFailed(
            "no_roles",
            "No role passed its checks, so the rules and the RACI letters have nothing to rest on. "
            "Nothing from this reply was kept. Retry asks again.",
            retryable=True,
        )
    with env.writing():  # the shared lock; refuses if the baseline was frozen meanwhile
        env.store.replace_units(env.initiative_id, KIND_ROLE, roles)
        env.store.replace_units(env.initiative_id, KIND_RESPONSIBILITY, responsibilities)
        env.store.replace_units(env.initiative_id, KIND_AUTHORITY, authorities)
        env.store.replace_units(env.initiative_id, KIND_SIGNATURE, signatures)
        env.store.mark_complete(env.initiative_id, "roles")
    work.roles = roles
    work.signatures = signatures
    work.kept_roles = len(roles) + len(signatures)
    work.notes.extend(page.notes)
    if page.flags:
        work.notes.append(
            f"{_embedded(page.flags)} instruction(s) found inside the documents were ignored "
            "while finding the roles."
        )
    work.sections["roles"] = {
        "proposed": len(role_refs) + len(sig_refs),
        "verified": len(verified),
        "rejected": len(role_refs) + len(sig_refs) - len(verified),
        "stored_roles": len(roles),
        "stored_signature_lines": len(signatures),
        "rejected_roles": rejected_roles,
        "rejected_signature_lines": rejected_lines,
        "possible_duplicates": len(page.possible_duplicates),
    }
    work.keep(ctx)


__all__ = ["find_roles"]
