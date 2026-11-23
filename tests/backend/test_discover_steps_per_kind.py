"""Stories: D2 (analysis: DIS-08, DIS-09, DIS-10, DIS-40, DIS-41), D3 (steps, flows and flags:
DIS-10 to DIS-13) and A4 (a failed or incomplete reply is asked again, never repaired: AIS-13).
The steps are asked for once for each kind of work, with prompt p03.extract_steps version 3
while it is NOT the active version in `prompts/registry.json` (CLAUDE.md rule 5a): a copy of the
prompts folder names the new versions active. Every page and every reply here is synthetic."""

import json
from pathlib import Path
from typing import Any

from tests.backend.discover_support import (
    MIXED_PDF,
    DiscoverRig,
    ScriptedGateway,
    p02_reply,
    p03_reply,
    stage_item,
    unit,
)
from tests.backend.test_discover_candidate_prompts import (
    candidate_prompts,
    lane_block,
    lane_v3,
)

LANES = {"Borrower": "Borrower", "Store": "Store keeper / Issuer"}
ALL_NEW = {
    "p02.transcribe_page": 2,
    "p03.extract_evidence_units": 2,
    "p03.propose_stages_and_lanes": 3,
    "p03.extract_steps": 3,
}

# Page 1 of MIXED_PDF has a text layer; page 2 is an image, transcribed as this swimlane page with
# two kinds of work written in its headings.
PAGE_2 = p02_reply(
    [
        lane_block("heading", "Equipment loan flow"),
        lane_block("heading", "Tool return flow"),
        lane_block("heading", LANES["Borrower"]),
        lane_block("heading", LANES["Store"]),
        lane_block("diagram_box", "Request an item", lane=LANES["Borrower"]),
        lane_block("diagram_box", "Check stock level", lane=LANES["Store"]),
        lane_block("diagram_box", "Return the tool", lane=LANES["Borrower"]),
        lane_block("connector", "", from_text="Request an item", to_text="Check stock level"),
    ]
)
ARROW = "Request an item → Check stock level"
SHARED = "The borrower asks the store keeper for a tool"

U_REQUEST, U_CHECK, U_RETURN, U_ARROW = (f"EU-S1-002-0{n}" for n in (1, 2, 3, 4))
U_SHARED = "EU-S1-001-01"

UNITS = p03_reply(
    [
        unit("u-1", "S1", 1, SHARED, subject="borrower", mode="text"),
        unit(
            "u-2",
            "S1",
            2,
            "Request an item",
            subject=LANES["Borrower"],
            mode="vision",
            variant="Equipment loan",
        ),
        unit(
            "u-3",
            "S1",
            2,
            "Check stock level",
            subject=LANES["Store"],
            mode="vision",
            variant="Equipment loan",
        ),
        unit(
            "u-4",
            "S1",
            2,
            "Return the tool",
            subject=LANES["Borrower"],
            mode="vision",
            variant="Tool return",
        ),
        unit("u-5", "S1", 2, ARROW, kind="other", mode="vision", variant="Equipment loan flow"),
    ]
)
# The ids are given by code, per page, in the order of the reply: page 1 has one unit, page 2 four.
U_REQUEST, U_CHECK, U_RETURN, U_ARROW = (f"EU-S1-002-0{n}" for n in (1, 2, 3, 4))


def stages_reply(variants: list[dict[str, Any]]) -> str:
    return json.dumps(
        {
            "stages": [
                stage_item(
                    "s-1", "Loan flow", [U_REQUEST], origin="HCLTech label", basis="Inferred"
                )
            ],
            "lanes": [
                lane_v3("l-1", "Borrower", [U_REQUEST], []),
                lane_v3("l-2", "Store keeper", [U_CHECK], ["Issuer"]),
            ],
            "variants": variants,
            "disputes": [],
            "notes": [],
            "flags": [],
        }
    )


KINDS = [
    {
        "temp_id": "v-1",
        "name": "Equipment loan",
        "aliases": ["Equipment loan flow"],
        "unit_ids": [U_REQUEST, U_CHECK, U_ARROW],
    },
    {"temp_id": "v-2", "name": "Tool return", "aliases": [], "unit_ids": [U_RETURN]},
]


def order(
    follows: str,
    unit_id: str,
    *,
    basis: str = "Stated",
    label: str | None = None,
    back: bool = False,
) -> dict[str, Any]:
    return {
        "step_temp_id": follows,
        "order_unit_id": unit_id,
        "order_basis": basis,
        "label": label,
        "is_return": back,
    }


def step3(
    temp: str,
    label: str,
    units: list[str],
    lane: str,
    *,
    confidence: str = "Low",
    follows: list[dict[str, Any]] | None = None,
    decision: bool = False,
) -> dict[str, Any]:
    return {
        "temp_id": temp,
        "label": label,
        "unit_ids": units,
        "lane": lane,
        "stage": "Loan flow",
        "variant": None,
        "basis": "Stated",
        "confidence": confidence,
        "order_from": follows or [],
        "position": "placed",
        "dispute_note": None,
        "is_control": False,
        "control_unit_id": None,
        "question_hint": None,
        "is_decision": decision,
    }


def steps3(steps: list[dict[str, Any]], unplaced: list[tuple[str, str]] | None = None) -> str:
    return json.dumps(
        {
            "steps": steps,
            "unplaced": [{"unit_id": u, "reason": r} for u, r in (unplaced or [])],
            "notes": [],
            "flags": [],
        }
    )


def units_block(request_text: str) -> str:
    """Only the units the model was given (the prompt's own worked example is outside it)."""
    return request_text.split("<units>", 1)[1].split("</units>", 1)[0]


def rig_for(tmp_path: Path, gateway: ScriptedGateway) -> DiscoverRig:
    folder = candidate_prompts(tmp_path, ALL_NEW)
    rig = DiscoverRig(tmp_path, gateway, prompt_dir=folder)
    rig.confirm_baseline()
    rig.add(MIXED_PDF)
    return rig


def base_gateway(stages: str) -> ScriptedGateway:
    return (
        ScriptedGateway()
        .script("p02.transcribe_page", PAGE_2)
        .script("p03.extract_evidence_units", UNITS)
        .script("p03.propose_stages_and_lanes", stages)
    )


# --- one map for each kind of work -------------------------------------------------------------


def test_D2_the_steps_are_asked_once_for_each_kind_and_the_shared_unit_goes_into_both(
    tmp_path: Path,
) -> None:
    loan = steps3(
        [
            step3("t-1", "Request an item", [U_REQUEST], "Borrower"),
            step3(
                "t-2",
                "Check stock level",
                [U_CHECK],
                "Issuer",  # an alias of Store keeper
                follows=[order("t-1", U_ARROW)],
            ),
            step3(
                "t-3",
                "asks the store keeper for a tool",
                [U_SHARED],
                "Borrower",
                confidence="High",
                follows=[order("t-2", U_SHARED, basis="Inferred")],
            ),
        ]
    )
    giving_back = steps3(
        [
            step3("t-1", "Return the tool", [U_RETURN], "Borrower"),
            step3(
                "t-2",
                "asks the store keeper for a tool",
                [U_SHARED],
                "Borrower",
                confidence="High",
                follows=[order("t-1", U_SHARED, basis="Inferred")],
            ),
        ]
    )
    gateway = base_gateway(stages_reply(KINDS)).script("p03.extract_steps", loan, giving_back)
    rig = rig_for(tmp_path, gateway)
    run, work = rig.go(2)
    assert run.status == "completed", run.error
    first, second = gateway.calls("p03.extract_steps")
    one, two = units_block(first.user_text), units_block(second.user_text)
    assert '"name":"Equipment loan"' in first.user_text and "Return the tool" not in one
    assert '"name":"Tool return"' in second.user_text and "Request an item" not in two
    assert SHARED in one and SHARED in two  # a unit of no kind goes to both
    assert '"mode":"vision"' in one  # the model is told how each unit was read
    assert [s.id for s in work.steps] == ["ST-01", "ST-02", "ST-03", "ST-04", "ST-05"]
    kinds = [(s.model_extra or {})["variant"] for s in work.steps]
    assert kinds == ["Equipment loan"] * 3 + ["Tool return"] * 2
    store_step = work.steps[1]
    assert (store_step.model_extra or {})["lane"] == "Store keeper"  # the alias was mapped by code
    assert (store_step.model_extra or {})["lane_id"] == "LN-02"
    arrow = next(f for f in work.flows if f.id == "FL-ST-01-ST-02")
    assert arrow.basis == "Stated" and (arrow.model_extra or {})["variant"] == "Equipment loan"
    steps_section = work.sections["steps"]
    assert isinstance(steps_section, dict)
    assert steps_section["steps_by_kind"] == {"Equipment loan": 3, "Tool return": 2}


def test_D2_the_kind_of_work_is_set_by_code_whatever_the_reply_says(tmp_path: Path) -> None:
    wrong = step3("t-1", "Return the tool", [U_RETURN], "Borrower")
    wrong["variant"] = "Equipment loan"
    only = steps3(
        [
            wrong,
            step3(
                "t-2",
                "asks the store keeper for a tool",
                [U_SHARED],
                "Borrower",
                confidence="High",
                follows=[order("t-1", U_SHARED, basis="Inferred")],
            ),
        ]
    )
    loan = steps3(
        [step3("t-1", "Request an item", [U_REQUEST], "Borrower")],
        [(U_CHECK, "duplicate"), (U_ARROW, "arrow_not_used"), (U_SHARED, "duplicate")],
    )
    gateway = base_gateway(stages_reply(KINDS)).script("p03.extract_steps", loan, only)
    run, work = rig_for(tmp_path, gateway).go(2)
    assert run.status == "completed", run.error
    assert [(s.model_extra or {})["variant"] for s in work.steps] == [
        "Equipment loan",
        "Tool return",
        "Tool return",
    ]
    section = work.sections["steps"]
    assert isinstance(section, dict) and section["unplaced_units"] == {
        U_ARROW: "arrow_not_used",
        U_CHECK: "duplicate",
        U_SHARED: "duplicate",
    }


# --- nothing is left out silently --------------------------------------------------------------


def one_kind_gateway(*replies: str) -> ScriptedGateway:
    return base_gateway(stages_reply([])).script("p03.extract_steps", *replies)


FULL = steps3(
    [
        step3("t-1", "Request an item", [U_REQUEST], "Borrower"),
        step3(
            "t-2", "Check stock level", [U_CHECK], "Store keeper", follows=[order("t-1", U_ARROW)]
        ),
        step3(
            "t-3",
            "Return the tool",
            [U_RETURN],
            "Borrower",
            follows=[order("t-2", U_RETURN, basis="Inferred")],
        ),
        step3(
            "t-4",
            "asks the store keeper for a tool",
            [U_SHARED],
            "Borrower",
            confidence="High",
            follows=[order("t-3", U_SHARED, basis="Inferred")],
        ),
    ]
)
MISSING_TWO = steps3([step3("t-1", "Request an item", [U_REQUEST], "Borrower")])


def test_A4_a_reply_that_leaves_units_out_is_asked_again_and_the_complete_one_is_kept(
    tmp_path: Path,
) -> None:
    gateway = one_kind_gateway(MISSING_TWO, FULL)
    run, work = rig_for(tmp_path, gateway).go(2)
    assert run.status == "completed", run.error
    assert len(gateway.calls("p03.extract_steps")) == 2
    assert [s.label for s in work.steps][0] == "Request an item" and len(work.steps) == 4
    assert not any(r.verifier == "steps_account_for_units" for r in run.reviews)


def test_A4_when_every_ask_leaves_units_out_the_last_is_kept_and_what_is_missing_is_listed(
    tmp_path: Path,
) -> None:
    gateway = one_kind_gateway(MISSING_TWO, MISSING_TWO, MISSING_TWO)
    run, work = rig_for(tmp_path, gateway).go(2)
    assert run.status == "completed", run.error
    assert len(gateway.calls("p03.extract_steps")) == 3
    assert len(work.steps) == 1
    left = {r.unit for r in run.reviews if r.verifier == "steps_account_for_units"}
    assert {U_CHECK, U_RETURN, U_SHARED} <= left  # named, never silent


# --- loops ---------------------------------------------------------------------------------------


def test_D3_an_arrow_back_to_an_earlier_step_is_kept_as_a_return_and_is_not_a_loop(
    tmp_path: Path,
) -> None:
    back = steps3(
        [
            step3(
                "t-1",
                "Request an item",
                [U_REQUEST],
                "Borrower",
                follows=[order("t-2", U_ARROW, label="No", back=True)],
            ),
            step3(
                "t-2",
                "Check stock level",
                [U_CHECK],
                "Store keeper",
                decision=True,
                follows=[order("t-1", U_ARROW)],
            ),
        ],
        [(U_RETURN, "other_kind_of_work"), (U_SHARED, "duplicate")],
    )
    gateway = one_kind_gateway(back)
    run, work = rig_for(tmp_path, gateway).go(2)
    assert run.status == "completed", run.error
    assert not any(r.verifier == "order_has_no_cycle" for r in run.rejections)
    returning = next(f for f in work.flows if f.id == "FL-ST-02-ST-01")
    assert (returning.model_extra or {})["is_return"] is True
    assert (returning.model_extra or {})["arrow_label"] == "No"
    assert (work.steps[1].model_extra or {})["is_decision"] is True
    assert all(s.verification != "rejected" for s in work.steps)
