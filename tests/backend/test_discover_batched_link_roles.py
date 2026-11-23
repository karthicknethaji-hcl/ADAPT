"""The links to the capability map and the roles are asked in parts (23 Nov 2026; spec 05 DIS-14,
DIS-17, DIS-20, DIS-24, DIS-26; spec 02 AIS-12, AIS-13).

The reason: on a live initiative of about 1,700 units one call for the links, and one for the roles,
wanted a reply longer than the 32,000 tokens a reply may have. That failure is not retryable, so
Retry could not help and Approve Baseline stayed blocked. Each stage now sends its units in parts
through the batch engine, splits a part that is cut off, joins the replies by code, and stores
nothing until every part is back. Replies here are chosen from the units named in the request, so it
does not matter how the work was cut or which part is asked first. Synthetic data only."""

from pathlib import Path
from typing import Any

import pytest

from ai.gateway import GatewayError, GatewayRequest
from discover.roles_merge import merge_role_replies
from discover.roles_replies import RolesReply
from tests.backend.discover_support import ScriptedGateway, link_reply, placement
from tests.backend.extract_support import (
    BORROWER,
    HEAD,
    KEEPER,
    UNIT_IDS,
    ExtractRig,
    good_roles,
    role_item,
    roles_reply,
    sig_item,
)
from tests.backend.test_discover_pipeline_full import U_QUICK, scripted
from tests.backend.test_discover_pipeline_steps import (
    U_APPROVAL,
    U_ISSUE,
    U_REQUEST,
    U_RETURN,
    U_SEGREGATION,
)

LINK = "p06.map_units_to_capabilities"
ROLES = "p08.extract_roles"
PLACED = {
    U_REQUEST: ("1.1.1", "1.1.1.1"),
    U_APPROVAL: ("1.1.1", None),
    U_ISSUE: ("1.1.2", None),
    U_SEGREGATION: ("1.1.2", None),
    U_RETURN: ("1.2.1", None),
}


def script(*replies: Any) -> list[str]:
    """Replies that are functions of the request, for the helpers that type them as text."""
    return list(replies)


def units_of(request: GatewayRequest) -> list[str]:
    return list(dict.fromkeys(UNIT_IDS.findall(request.user_text)))


def smart_link(request: GatewayRequest) -> str:
    """The links for whichever units this call carries."""
    rows = []
    for unit in units_of(request):
        l3, l4 = PLACED.get(unit, (None, None))
        reason = None if l3 else "It is about no single capability"
        rows.append(placement(unit, l3, l4=l4, reason=reason))
    return link_reply(rows)


def smart_roles(request: GatewayRequest) -> str:
    """The roles for whichever units this call carries. The borrower is named in two parts, once
    with a capital: the join must make it one role."""
    ids = units_of(request)
    roles: list[dict[str, Any]] = []
    signatures: list[dict[str, Any]] = []
    if U_REQUEST in ids:
        roles.append(role_item("r-1", "borrower", [U_REQUEST]))
    if U_RETURN in ids:
        roles.append(role_item("r-2", "Borrower", [U_RETURN], responsibilities=[(None, U_RETURN)]))
    if U_APPROVAL in ids:
        roles.append(role_item("r-3", HEAD, [U_APPROVAL], authority=[U_APPROVAL]))
    if U_ISSUE in ids:
        roles.append(role_item("r-4", KEEPER, [U_ISSUE], responsibilities=[("Issue", U_ISSUE)]))
    for number, role in enumerate(roles, start=1):
        role["temp_id"] = f"r-{number}"
    return roles_reply(roles, signatures)


def cut_off_above(limit: int, reply: Any) -> Any:
    def reply_for(request: GatewayRequest) -> str:
        if len(units_of(request)) > limit:
            raise GatewayError("truncated", "The reply was cut off at max_tokens (16000).")
        return str(reply(request))

    return reply_for


def link_rig(tmp_path: Path, reply: Any, *, concurrency: int = 1) -> Any:
    rig = scripted(tmp_path, link=script(reply), gateway=ScriptedGateway(strict=False))
    rig.concurrency = concurrency
    return rig


def quick(monkeypatch: pytest.MonkeyPatch, *, part: int, stage: str, floor: int = 1) -> None:
    """Small parts for one stage only: the other stage keeps its scripted whole-document reply."""
    if stage == "links":
        monkeypatch.setattr("discover.stage_link.LINK_BATCH_UNITS", part)
        monkeypatch.setattr("discover.stage_link.LINK_FLOOR", floor)
    else:
        monkeypatch.setattr("discover.stage_roles.ROLES_BATCH_UNITS", part)
        monkeypatch.setattr("discover.stage_roles.ROLES_FLOOR", floor)
    monkeypatch.setattr("discover.batching.BACKOFF_SECONDS", 0.0)


# --- the links ------------------------------------------------------------------------------------


def test_DIS_14_the_links_are_asked_in_parts_and_every_unit_is_placed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    quick(monkeypatch, part=2, stage="links")
    rig = link_rig(tmp_path, smart_link)
    run = rig.analyse()
    assert run.status == "completed", run.error
    calls = rig.gateway.calls(LINK)
    assert len(calls) == 3 and all(len(units_of(c)) <= 2 for c in calls)
    units = {u.id: u for u in rig.units()}
    for unit_id, (l3, _l4) in PLACED.items():
        placed = (units[unit_id].model_extra or {})["placement"]
        assert placed is not None and placed["l3_id"] == l3, unit_id
    assert (units[U_QUICK].model_extra or {})["placement"]["l3_id"] is None
    assert "linked" in rig.store.read_state(rig.id).completed


def test_DIS_14_parts_asked_at_once_give_the_same_links_as_one_at_a_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    quick(monkeypatch, part=2, stage="links")
    stored = []
    for name, workers in (("one", 1), ("three", 3)):
        rig = link_rig(tmp_path / name, smart_link, concurrency=workers)
        assert rig.analyse().status == "completed"
        stored.append(
            {u.id: (u.model_extra or {})["placement"] for u in rig.units()},
        )
    assert stored[0] == stored[1]


def test_AIS_12_a_links_part_that_is_cut_off_is_split_not_asked_again_bigger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    quick(monkeypatch, part=6, stage="links")
    rig = link_rig(tmp_path, cut_off_above(2, smart_link))
    run = rig.analyse()
    assert run.status == "completed", run.error
    sizes = [len(units_of(c)) for c in rig.gateway.calls(LINK)]
    assert sizes[0] == 6 and sizes.count(6) == 1  # the whole part was not asked twice
    assert (rig.run_files(run.run_id)["result"])["links"]["splits"] >= 1
    placed = [u for u in rig.units() if (u.model_extra or {}).get("placement") is not None]
    assert len(placed) == 6


def test_AIS_13_links_that_cannot_be_done_fail_the_stage_keep_the_map_and_offer_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    quick(monkeypatch, part=2, stage="links")

    def always_cut_off(request: GatewayRequest) -> str:
        raise GatewayError("truncated", "The reply was cut off at max_tokens (16000).")

    rig = link_rig(tmp_path, always_cut_off)
    run = rig.analyse()
    assert run.status == "failed" and run.error is not None
    assert run.error.kind == "links_not_processed" and run.error.retryable
    assert "Retry" in run.error.message
    assert len(rig.units("process_step")) == 4  # the map built before is kept
    assert rig.store.read_state(rig.id).completed == ["assembled"]
    assert all((u.model_extra or {}).get("placement") is None for u in rig.units())


# --- the roles ------------------------------------------------------------------------------------


def test_DIS_20_the_roles_are_asked_in_parts_and_joined_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    quick(monkeypatch, part=2, stage="roles")
    rig = ExtractRig(tmp_path, roles=script(smart_roles), gateway=ScriptedGateway(strict=False))
    run = rig.go()
    assert run.status == "completed", run.error
    calls = rig.gateway.calls(ROLES)
    assert len(calls) == 3 and all(len(units_of(c)) <= 2 for c in calls)
    roles = {u.label: u for u in rig.units("role")}
    assert set(roles) == {"borrower", HEAD, KEEPER}  # the spelling met first names the role
    assert len(rig.units("role")) == 3  # the borrower of two parts is one role
    borrower = next(u for u in rig.units("role") if u.label.lower() == "borrower")
    assert {r["unit_id"] for r in (borrower.model_extra or {})["tier_units"]} == {
        U_REQUEST,
        U_RETURN,
    }
    assert [u.id for u in rig.units("role")] == ["RL-01", "RL-02", "RL-03"]
    assert "roles" in rig.completed() and "raci" in rig.completed()
    assert rig.rig.run_files(run.run_id)["result"]["roles_batching"]["calls"] == 3


def test_DIS_20_the_same_roles_come_out_whether_asked_in_one_call_or_in_parts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One call that answers as a person would (one borrower role) against three parts that the
    code joins: the stored roles are the same, and the one-call reply is used as it came."""
    one_call = roles_reply(
        [
            role_item("r-1", "borrower", [U_REQUEST], responsibilities=[(None, U_RETURN)]),
            role_item("r-2", HEAD, [U_APPROVAL], authority=[U_APPROVAL]),
            role_item("r-3", KEEPER, [U_ISSUE], responsibilities=[("Issue", U_ISSUE)]),
        ]
    )
    whole = ExtractRig(
        tmp_path / "whole", roles=script(one_call), gateway=ScriptedGateway(strict=False)
    )
    assert whole.go().status == "completed"
    quick(monkeypatch, part=2, stage="roles")
    parts = ExtractRig(
        tmp_path / "parts",
        roles=script(smart_roles),
        gateway=ScriptedGateway(strict=False),
        concurrency=3,
    )
    assert parts.go().status == "completed"
    assert len(whole.rig.gateway.calls(ROLES)) == 1 and len(parts.gateway.calls(ROLES)) == 3

    def shape(rig: ExtractRig) -> list[tuple[str, str, str, tuple[str, ...]]]:
        return sorted(
            (
                u.id,
                u.label,
                str((u.model_extra or {})["tier"]),
                tuple(sorted(str(x) for x in (u.model_extra or {})["unit_ids"])),
            )
            for u in rig.units("role")
        )

    assert shape(whole) == shape(parts)


def test_AIS_12_a_roles_part_that_is_cut_off_is_split(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    quick(monkeypatch, part=6, stage="roles")
    rig = ExtractRig(
        tmp_path,
        roles=script(cut_off_above(2, smart_roles)),
        gateway=ScriptedGateway(strict=False),
    )
    run = rig.go()
    assert run.status == "completed", run.error
    sizes = [len(units_of(c)) for c in rig.gateway.calls(ROLES)]
    assert sizes[0] == 6 and sizes.count(6) == 1
    assert rig.rig.run_files(run.run_id)["result"]["roles_batching"]["splits"] >= 1
    assert len(rig.units("role")) == 3


def test_AIS_13_roles_that_cannot_be_done_store_nothing_and_offer_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    quick(monkeypatch, part=2, stage="roles")

    def broken_on_one_unit(request: GatewayRequest) -> str:
        if U_APPROVAL in units_of(request):
            raise GatewayError("truncated", "The reply was cut off at max_tokens (16000).")
        return smart_roles(request)

    rig = ExtractRig(
        tmp_path, roles=script(broken_on_one_unit), gateway=ScriptedGateway(strict=False)
    )
    run = rig.go()
    assert run.status == "failed" and run.error is not None
    assert run.error.kind == "roles_not_processed" and run.error.retryable
    assert rig.units("role") == [] and "roles" not in rig.completed()


# --- the join, on its own -------------------------------------------------------------------------


def _reply(*roles: dict[str, Any], sigs: tuple[dict[str, Any], ...] = ()) -> RolesReply:
    return RolesReply.model_validate_json(roles_reply(list(roles), list(sigs)))


def test_DIS_20_roles_with_one_name_after_normalising_become_one_role_with_the_union() -> None:
    first = _reply(
        role_item(
            "r-1",
            "Receiving Authority",
            ["U1"],
            tier="supporting",
            aliases=[("RA", "U1")],
            responsibilities=[("Duties", "U1")],
            variants=["Cold Work"],
            hint="Who signs?",
        )
    )
    second = _reply(
        role_item(
            "r-1",
            "receiving  authority.",
            ["U2"],
            tier="core",
            aliases=[("RA", "U1"), ("R.A.", "U2")],
            responsibilities=[("Duties", "U1"), (None, "U2")],
            authority=["U2"],
            qualification=["U3"],
            variants=["Cold Work", "Hot Work"],
        )
    )
    merged = merge_role_replies([first, second])
    assert len(merged.roles) == 1
    role = merged.roles[0]
    assert role.name == "Receiving Authority" and role.temp_id == "r-1"  # the first spelling
    assert role.tier == "core"  # core when any part says so
    assert role.tier_unit_ids == ["U1", "U2"]
    assert [(a.text, a.unit_id) for a in role.aliases] == [("RA", "U1"), ("R.A.", "U2")]
    assert [r.unit_id for r in role.responsibilities] == ["U1", "U2"]
    assert role.authority_unit_ids == ["U2"] and role.qualification_unit_ids == ["U3"]
    assert role.variants == ["Cold Work", "Hot Work"] and role.question_hint == "Who signs?"


def test_DIS_20_names_that_only_look_alike_stay_two_roles() -> None:
    merged = merge_role_replies(
        [
            _reply(role_item("r-1", "Issuing Authority", ["U1"])),
            _reply(role_item("r-1", "Issuer", ["U2"]), role_item("r-2", "Area Owner", ["U3"])),
        ]
    )
    assert [r.name for r in merged.roles] == ["Issuing Authority", "Issuer", "Area Owner"]
    assert [r.temp_id for r in merged.roles] == ["r-1", "r-2", "r-3"]  # numbered again, no clash


def test_DIS_24_a_signature_line_names_the_joined_role_in_its_spelling() -> None:
    merged = merge_role_replies(
        [
            _reply(role_item("r-1", "Receiving Authority", ["U1"])),
            _reply(
                role_item("r-1", "receiving authority", ["U2"]),
                sigs=(sig_item("U2", "receiving authority"),),
            ),
        ]
    )
    assert [line.role_name for line in merged.signature_lines] == ["Receiving Authority"]


def test_DIS_20_the_join_does_not_depend_on_anything_but_the_order_of_the_parts() -> None:
    pages = [
        _reply(role_item("r-1", "A", ["U1"])),
        _reply(role_item("r-1", "B", ["U2"]), role_item("r-2", "a", ["U3"])),
    ]
    assert merge_role_replies(pages) == merge_role_replies(list(pages))
    assert [r.name for r in merge_role_replies(pages).roles] == ["A", "B"]


def test_DIS_20_one_part_joined_alone_is_the_same_reply_with_the_same_ids() -> None:
    page = RolesReply.model_validate_json(good_roles())
    merged = merge_role_replies([page])
    assert [r.name for r in merged.roles] == [BORROWER, HEAD, KEEPER]
    assert [r.temp_id for r in merged.roles] == ["r-1", "r-2", "r-3"]


def test_DIS_20_a_role_with_an_alias_that_is_another_roles_name_is_that_role() -> None:
    """Part one names "Permit Issuer" with the alias "PI"; part two met only "PI". A unit states
    the alias, so they are one role: kept apart, the alias check would reject the better-evidenced
    one and the evidence would be lost to where the cut fell."""
    merged = merge_role_replies(
        [
            _reply(role_item("r-1", "Permit Issuer", ["U1"], aliases=[("PI", "U1")])),
            _reply(
                role_item("r-1", "PI", ["U2"], responsibilities=[(None, "U2")]),
                role_item("r-2", "Area Owner", ["U3"]),
            ),
        ]
    )
    assert [r.name for r in merged.roles] == ["Permit Issuer", "Area Owner"]
    issuer = merged.roles[0]
    assert issuer.tier_unit_ids == ["U1", "U2"]
    assert [r.unit_id for r in issuer.responsibilities] == ["U2"]
    assert [a.text for a in issuer.aliases] == ["PI"]


def test_DIS_24_a_signature_line_for_the_absorbed_name_names_the_joined_role() -> None:
    merged = merge_role_replies(
        [
            _reply(role_item("r-1", "Permit Issuer", ["U1"], aliases=[("PI", "U1")])),
            _reply(
                role_item("r-1", "PI", ["U2"]),
                sigs=(sig_item("U2", "PI"),),
            ),
        ]
    )
    assert [line.role_name for line in merged.signature_lines] == ["Permit Issuer"]
