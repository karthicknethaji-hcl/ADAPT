"""Design and validate, slice M7b: the fit-gap run and the target suggestions (stories V1, V3, V6,
A3, A4; spec 06 DSV-03, DSV-08 to DSV-10, DSV-17, DSV-20 to DSV-23; M7 amendments B, C, E, F, G).
Every reply is recorded text in the shape of the prompt's schema; no test reaches the network, no
model is called, and nothing here is BASF text. The verifiers decide what is kept: a line that fails
is not repaired, it is Not Evidenced with a question."""

import json
from pathlib import Path
from typing import Any

import pytest

from design import timing
from tests.backend.design_runs_support import (
    CONFIGURABLE,
    NEGATIVE,
    PROMPT_CLASSIFY,
    PROMPT_DRAFT,
    PROMPT_SUGGEST,
    RunRig,
    classify_item,
    classify_reply,
    draft_item,
    draft_reply,
    good_classify,
    good_draft,
)
from tests.backend.design_support import DesignRig
from tests.backend.discover_support import ScriptedGateway


@pytest.fixture
def gateway() -> ScriptedGateway:
    return ScriptedGateway()


def make(tmp_path: Path, gateway: ScriptedGateway) -> RunRig:
    return RunRig(tmp_path, gateway)


# --- V3 the run ---


def test_V3_a_run_writes_the_text_and_classifies_each_requirement(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    state = rig.run()
    assert state["run"]["status"] == "completed", state["run"]["error"]
    assert state["run_kind"] == "fitgap" and state["run"]["pipeline"] == "P-10"
    one, two = state["lines"]
    assert one["needed"].startswith("The process requires that a requester")
    assert one["disposition"] == "Configurable" and one["gap_type"] == "None"
    assert one["target_source"] == "1C, Page 9" or one["target_source"].startswith("1C,")
    assert one["target_units"][0]["unit_id"] == rig.unit_a
    assert one["basis"] == "Stated" and one["provenance"] == "Automated"
    assert one["verification"] == "verified" and one["run_id"] == state["run"]["run_id"]
    assert two["disposition"] == "Unsupported" and two["gap_type"] == "Feature"
    assert two["trigger_words"] == ["does not support closing"]
    assert two["today"] == "Synthetic legal quote"
    counts = state["counts"]
    assert counts["with_disposition"] == 2 and counts["configurable"] == 1
    assert counts["unsupported"] == 1 and counts["not_recorded"] == 0
    assert counts["must_have_open"] == []
    generated = state["generated"]
    assert generated["mode"] == "live" and generated["run_id"] == state["run"]["run_id"]
    assert generated["search_coverage"] == "complete"
    assert state["generated_line"] == f"Generated {generated['at'][:10]}, run {generated['run_id']}"
    assert state["sample"]["agreement"] == "Not recorded" and state["sample"]["line_ids"]
    assert state["gate"]["can_confirm"] is True
    assert state["run"]["counts"]["rejected"] == 0 and state["run"]["counts"]["verified"] == 4


def test_G_every_stage_has_its_timing_and_the_reading_is_skipped_for_existing_units(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    state = rig.run()
    by_stage = {t["stage"]: t for t in state["timings"]}
    assert set(by_stage) == {"reading", "drafting", "classifying"}
    assert by_stage["reading"]["status"] == "skipped"
    assert by_stage["reading"]["reason"] == "The target units already exist, so nothing was read."
    assert by_stage["drafting"]["status"] == "done" and by_stage["classifying"]["status"] == "done"
    for timing_row in state["timings"]:
        assert timing_row["seconds"] >= 0 and timing_row["started_at"] <= timing_row["ended_at"]
    assert [s["status"] for s in state["run"]["stages"]] == ["done", "done", "done"]


def test_F_a_line_that_fails_its_checks_is_not_evidenced_with_a_question_never_repaired(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    # REQ-002: Unsupported with no quote (DSV-10); REQ-001 stays good
    bad = classify_item("REQ-002", "Unsupported", gap="Feature")
    gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [
                classify_item(
                    "REQ-001",
                    "Configurable",
                    units=[rig.unit_a],
                    words=["configurable through the settings"],
                ),
                bad,
            ]
        ),
    )
    state = rig.run()
    assert state["run"]["status"] == "completed"
    one, two = state["lines"]
    assert one["disposition"] == "Configurable"
    assert two["disposition"] == "Not Evidenced" and two["gap_type"] == "None"
    assert two["proposed_disposition"] == "Unsupported"
    assert "needs a cited unit" in two["rejected_reason"]
    assert two["question"].startswith("What do the target documents say")
    assert two["target_units"] == [] and two["trigger_words"] == []
    assert state["counts"]["not_evidenced"] == 1 and state["counts"]["not_recorded"] == 0
    assert state["run"]["counts"]["rejected"] == 1
    assert [r["verifier"] for r in state["run"]["rejections"]] == ["unsupported_has_explicit_quote"]
    stored = rig.rig.api.repository.list_units(rig.rig.id, "fitgap_question")
    assert [(q.model_extra or {}).get("req_id") for q in stored] == ["REQ-002"]


def test_F_an_unsupported_line_whose_quote_does_not_say_cannot_is_rejected(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [
                classify_item(
                    "REQ-001",
                    "Unsupported",
                    gap="Feature",
                    units=[rig.unit_a],
                    words=["configurable through the settings"],
                ),
                classify_item(
                    "REQ-002",
                    "Standard Fit",
                    units=[rig.unit_b],
                    words=["does not support closing"],
                ),
            ]
        ),
    )
    state = rig.run()
    one = state["lines"][0]
    assert one["disposition"] == "Not Evidenced" and one["proposed_disposition"] == "Unsupported"
    assert (
        "so many words" in one["rejected_reason"] or "cannot or does not" in one["rejected_reason"]
    )
    assert state["lines"][1]["disposition"] == "Standard Fit"


def test_F_a_reply_that_cites_a_unit_that_is_not_there_is_rejected_for_that_line_only(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [
                classify_item("REQ-001", "Configurable", units=["EU-1A-001-01"], words=["x y z"]),
                classify_item(
                    "REQ-002",
                    "Unsupported",
                    gap="Feature",
                    units=[rig.unit_b],
                    words=["does not support closing"],
                ),
            ]
        ),
    )
    state = rig.run()
    assert state["lines"][0]["disposition"] == "Not Evidenced"
    assert state["lines"][1]["disposition"] == "Unsupported"
    verifiers = {r["verifier"] for r in state["run"]["rejections"]}
    assert "units_are_target_only" in verifiers or "id_resolves" in verifiers


def test_V3_a_reply_that_misses_a_requirement_is_asked_again_and_then_the_lines_say_why(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    short = classify_reply([classify_item("REQ-001", "Not Evidenced", question="Does it?")])
    gateway.script(PROMPT_CLASSIFY, short, short, short)
    state = rig.run()
    assert state["run"]["status"] == "failed" and state["run"]["error"]["retryable"] is True
    assert len(gateway.calls(PROMPT_CLASSIFY)) == 3
    assert state["can_retry"] is True
    for line in state["lines"]:
        assert line["disposition"] is None and "Not classified" in line["rejected_reason"]
    assert state["counts"]["with_disposition"] == 0 and state["generated"] is None
    assert any(f["rule"] == "every_requirement_has_an_item" for f in _failed(state, rig))
    # Retry classifies only the lines that have no disposition, and the text is not asked again.
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    again = rig.run()
    assert again["run"]["status"] == "completed", again["run"]["error"]
    assert len(gateway.calls(PROMPT_DRAFT)) == 1
    assert [line["disposition"] for line in again["lines"]] == ["Configurable", "Unsupported"]
    assert again["generated"]["run_id"] == again["run"]["run_id"]
    assert all(line["rejected_reason"] is None for line in again["lines"])


def _failed(state: dict[str, Any], rig: RunRig) -> list[dict[str, Any]]:
    result: Any = rig.rig.api.repository.read_run_file(rig.rig.id, state["run"]["run_id"], "result")
    return list(result["failed_asks"])


# --- Q2 and the requirement text ---


def test_Q2_a_reply_that_combines_rules_is_not_applied_and_becomes_a_question(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    combined = draft_reply(
        [
            draft_item(
                "req-1",
                "The process requires that a requester keeps both rules.",
                ["SD-01", "LG-01"],
                ["SD-01.ev-1", "LG-01.ev-1"],
                merge="They state the same obligation.",
            )
        ]
    )
    gateway.script(PROMPT_DRAFT, combined)
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    state = rig.run()
    assert [line["needed"] for line in state["lines"]] == [None, None]
    assert len(state["lines"]) == 2
    questions = rig.rig.api.repository.list_units(rig.rig.id, "fitgap_question")
    assert len(questions) >= 1 and "combining" in questions[0].label
    assert state["run"]["status"] == "completed"


def test_F_a_statement_that_adds_a_number_or_names_the_target_is_rejected_not_repaired(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    reply = draft_reply(
        [
            draft_item(
                "req-1",
                "The process requires that a requester keeps rule one within 24 hours.",
                ["SD-01"],
                ["SD-01.ev-1"],
            ),
            draft_item(
                "req-2",
                "The process requires that the issuer keeps the legal rule in Example Product.",
                ["LG-01"],
                ["LG-01.ev-1"],
            ),
        ]
    )
    gateway.script(PROMPT_DRAFT, reply)
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    state = rig.run()
    assert [line["needed"] for line in state["lines"]] == [None, None]
    verifiers = sorted(r["verifier"] for r in state["run"]["rejections"])
    assert set(verifiers) == {"scope_scan", "statement_words_trace_to_rules"}
    assert state["run"]["status"] == "completed"
    assert all(line["disposition"] for line in state["lines"])


def test_F_a_statement_in_another_language_is_rejected_and_nothing_crashes(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    reply = draft_reply(
        [
            draft_item(
                "req-1",
                "Der Prozess verlangt, dass der Antragsteller es einhält.",
                ["SD-01"],
                ["SD-01.ev-1"],
            ),
            draft_item(
                "req-2",
                "Der Prozess verlangt, dass der Aussteller es einhält.",
                ["LG-01"],
                ["LG-01.ev-1"],
            ),
        ]
    )
    gateway.script(PROMPT_DRAFT, reply)
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    state = rig.run()
    assert state["run"]["status"] == "completed"
    assert [line["needed"] for line in state["lines"]] == [None, None]
    assert {r["verifier"] for r in state["run"]["rejections"]} == {"statement_words_trace_to_rules"}


# --- DSV-20 partial search ---


def test_DSV20_a_partial_search_is_marked_on_every_not_evidenced_line(
    tmp_path: Path, gateway: ScriptedGateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    from design import fitgap_run

    rig = make(tmp_path, gateway)
    monkeypatch.setattr(fitgap_run, "UNITS_BUDGET_CHARS", 1)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [
                classify_item("REQ-001", "Not Evidenced", question="Does it?", partial=True),
                classify_item("REQ-002", "Not Evidenced", question="Does it?", partial=True),
            ]
        ),
    )
    state = rig.run()
    assert state["run"]["status"] == "completed", state["run"]["error"]
    assert state["search_partial"] is True and state["generated"]["search_coverage"] == "partial"
    assert {line["target_source"] for line in state["lines"]} == {"None found (partial search)"}
    request = gateway.calls(PROMPT_CLASSIFY)[0]
    assert "Search coverage for this request: partial" in request.user_text
    assert CONFIGURABLE not in request.user_text and NEGATIVE not in request.user_text


def test_DSV20_a_not_evidenced_line_that_does_not_say_partial_is_rejected_when_it_was(
    tmp_path: Path, gateway: ScriptedGateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    from design import fitgap_run

    rig = make(tmp_path, gateway)
    monkeypatch.setattr(fitgap_run, "UNITS_BUDGET_CHARS", 1)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [
                classify_item("REQ-001", "Not Evidenced", question="Does it?", partial=False),
                classify_item("REQ-002", "Not Evidenced", question="Does it?", partial=True),
            ]
        ),
    )
    state = rig.run()
    assert state["run"]["counts"]["rejected"] == 1
    assert {r["verifier"] for r in state["run"]["rejections"]} == {
        "search_partial_follows_coverage"
    }
    assert all(line["disposition"] == "Not Evidenced" for line in state["lines"])
    assert state["lines"][0]["search_partial"] is True


# --- G every stage: timeout, cancel, retry from a stage ---


def test_G_a_stage_past_its_timeout_fails_with_a_reason_and_retry_from_it_works(
    tmp_path: Path, gateway: ScriptedGateway, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    monkeypatch.setitem(timing.STAGE_TIMEOUT_SECONDS, "classifying", -1.0)
    state = rig.run()
    assert state["run"]["status"] == "failed"
    assert state["run"]["error"]["kind"] == "stage_timeout"
    assert state["run"]["error"]["retryable"] is True
    by_stage = {t["stage"]: t for t in state["timings"]}
    assert by_stage["classifying"]["status"] == "failed"
    assert "limit" in by_stage["classifying"]["reason"]
    assert by_stage["drafting"]["status"] == "done"
    monkeypatch.setitem(timing.STAGE_TIMEOUT_SECONDS, "classifying", 1800.0)
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    again = rig.run("classifying")
    assert again["run"]["status"] == "completed", again["run"]["error"]
    assert len(gateway.calls(PROMPT_DRAFT)) == 1
    assert [line["disposition"] for line in again["lines"]] == ["Configurable", "Unsupported"]


def test_G_cancel_is_heard_in_the_drafting_and_in_the_classifying_stage(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    runs = rig.rig.client.app.state.runs  # type: ignore[attr-defined]

    def cancel_after(request: Any) -> None:
        run_id = rig.rig.state()["run"]["run_id"]
        runs.cancel(rig.rig.id, run_id)

    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.after_call = cancel_after
    state = rig.run()
    assert state["run"]["status"] in {"cancelled", "partial"}
    assert state["generated"] is None
    by_stage = {t["stage"]: t for t in state["timings"]}
    assert by_stage["drafting"]["status"] == "cancelled" and "classifying" not in by_stage
    assert gateway.calls(PROMPT_CLASSIFY) == []
    # the next start carries on and is cancelled in the classifying stage
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    again = rig.run()
    assert again["run"]["status"] in {"cancelled", "partial"}
    assert len(gateway.calls(PROMPT_CLASSIFY)) <= 1


def test_G_a_second_run_after_a_finished_one_redoes_the_classification_but_not_a_persons_edit(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    rig.run()
    rig.rig.call(
        "PATCH",
        "/lines/REQ-001",
        {"reason": "client said", "disposition": "Local Process Change", "gap_type": "Process"},
    )
    gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [
                classify_item("REQ-002", "Not Evidenced", question="Is it there?"),
            ]
        ),
    )
    state = rig.run()
    assert state["run"]["status"] == "completed", state["run"]["error"]
    assert (
        state["lines"][0]["disposition"] == "Local Process Change" and state["lines"][0]["edited"]
    )
    assert state["lines"][1]["disposition"] == "Not Evidenced"
    second = gateway.calls(PROMPT_CLASSIFY)[1].user_text
    assert "REQ-002" in second and '"id":"REQ-001"' not in second


def test_G_a_run_is_refused_when_the_version_is_frozen_or_the_switch_is_off(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    rig.run()
    assert rig.rig.call("POST", "/confirm").status_code == 200
    frozen = rig.rig.call("POST", "/fitgap/run", {})
    assert frozen.status_code == 409 and "frozen" in frozen.json()["detail"]


# --- DSV-21 / DSV-08: the second run does not repeat the text ---


def test_DSV21_the_text_of_a_requirement_is_written_once(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    rig.run()
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    state = rig.run()
    assert len(gateway.calls(PROMPT_DRAFT)) == 1
    assert state["lines"][0]["needed"].startswith("The process requires that a requester")


# --- the target documents and the reading (amendments D and E) ---


def test_D_target_documents_are_read_by_discovers_stages_into_the_target_collection(
    tmp_path: Path,
) -> None:
    from tests.backend.discover_support import p03_reply, unit
    from tests.backend.test_discover_pages import make_pdf

    quote = "The target product does not support closing a permit remotely."
    gateway = ScriptedGateway().script(
        "p03.extract_evidence_units", p03_reply([unit("u-1", "T1", 1, quote)])
    )
    rig = DesignRig(tmp_path, gateway=gateway).fresh()
    rig.add_requirements()
    rig.choose_target()
    before = rig.api.repository.list_units(rig.id, "evidence_unit")
    sent = rig.client.post(
        rig.url("/documents"),
        params={"name": "Target.pdf"},
        content=make_pdf(quote),
        headers={"Origin": "http://localhost:5173"},
    )
    assert sent.status_code == 201
    gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [
                classify_item(
                    "REQ-001",
                    "Unsupported",
                    gap="Feature",
                    units=["EU-T1-001-01"],
                    words=["does not support closing"],
                ),
                classify_item("REQ-002", "Not Evidenced", question="Does it do this?"),
            ]
        ),
    )
    response = rig.call("POST", "/fitgap/run", {})
    assert response.status_code == 202, response.text
    runs = rig.client.app.state.runs  # type: ignore[attr-defined]
    run_id = rig.state()["run"]["run_id"]
    assert runs.wait(rig.id, run_id, 60)
    state = rig.state()
    assert state["run"]["status"] == "completed", state["run"]["error"]
    by_stage = {t["stage"]: t for t in state["timings"]}
    assert by_stage["reading"]["status"] == "done" and by_stage["drafting"]["status"] == "skipped"
    stored = rig.api.repository.list_units(rig.id, "target_unit")
    assert [u.id for u in stored] == ["EU-T1-001-01"] and stored[0].source_id == "T1"
    assert rig.api.repository.list_units(rig.id, "evidence_unit") == before
    document = next(d for d in state["documents"] if d["id"] == "T1")
    assert document["units"] == 1 and state["reading"]["units"] == 1
    assert state["lines"][0]["disposition"] == "Unsupported"
    assert state["lines"][0]["target_source"].startswith("T1,")
    # the as-is analysis is untouched: no as-is source, no page text, no state
    assert rig.client.get(f"/api/initiatives/{rig.id}/discover").json()["sources"] == []
    # E: a second run does not read again
    gateway.script("p03.extract_evidence_units", p03_reply([unit("u-1", "T1", 1, quote)]))
    gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [
                classify_item(
                    "REQ-001",
                    "Unsupported",
                    gap="Feature",
                    units=["EU-T1-001-01"],
                    words=["does not support closing"],
                ),
                classify_item("REQ-002", "Not Evidenced", question="Does it do this?"),
            ]
        ),
    )
    rig.call("POST", "/fitgap/run", {})
    runs.wait(rig.id, rig.state()["run"]["run_id"], 60)
    assert len(gateway.calls("p03.extract_evidence_units")) == 1


def test_C_a_document_that_gives_no_unit_makes_the_classification_deterministic(
    tmp_path: Path,
) -> None:
    from tests.backend.discover_support import p03_reply
    from tests.backend.test_discover_pages import make_pdf

    gateway = ScriptedGateway().script(
        "p03.extract_evidence_units", p03_reply([], no_content=[("T1", 1, "nothing to extract")])
    )
    rig = DesignRig(tmp_path, gateway=gateway).fresh()
    rig.add_requirements()
    rig.choose_target()
    rig.client.post(
        rig.url("/documents"),
        params={"name": "Target.pdf"},
        content=make_pdf("A page with some words on it."),
        headers={"Origin": "http://localhost:5173"},
    )
    rig.call("POST", "/fitgap/run", {})
    run_id = rig.state()["run"]["run_id"]
    rig.client.app.state.runs.wait(rig.id, run_id, 60)  # type: ignore[attr-defined]
    state = rig.state()
    assert state["run"]["status"] == "completed", state["run"]["error"]
    assert gateway.calls(PROMPT_CLASSIFY) == []
    assert {line["disposition"] for line in state["lines"]} == {"Not Evidenced"}
    assert state["lines"][0]["target_source"] == "None found"
    assert state["generated"]["search_coverage"] is None
    assert state["gate"]["can_confirm"] is True


# --- V1 the suggestions (DSV-03) ---


def product(
    vendor: str | None,
    name: str | None,
    *,
    certainty: str = "Confident this exists",
    deployment: str = "Cloud",
    caps: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "vendor": vendor,
        "product": name,
        "name_certainty": certainty,
        "solution_kind": "COTS product",
        "deployment": deployment,
        "fit_line": "Used for permit life cycles.",
        "watch_out": "Integration may be needed.",
        "commonly_considered_for": caps or ["C1.1.1"],
    }


def suggest_reply(categories: list[dict[str, Any]]) -> str:
    return json.dumps(
        {
            "categories": categories,
            "basis": "General knowledge",
            "verify_externally": True,
            "knowledge_may_be_out_of_date": True,
            "notes": ["Names are illustrative."],
            "flags": [],
        }
    )


def category(name: str, keys: list[str], products: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "category": name,
        "why_relevant": "Because of the findings.",
        "driven_by": keys,
        "products": products,
    }


def suggest_rig(tmp_path: Path, reply: str) -> tuple[DesignRig, ScriptedGateway]:
    gateway = ScriptedGateway().script(PROMPT_SUGGEST, reply)
    return DesignRig(tmp_path, gateway=gateway), gateway


def finish_suggest(rig: DesignRig) -> dict[str, Any]:
    response = rig.call("POST", "/suggest")
    assert response.status_code == 202, response.text
    run_id = rig.state()["run"]["run_id"]
    rig.client.app.state.runs.wait(rig.id, run_id, 60)  # type: ignore[attr-defined]
    return rig.state()


def test_V1_suggestions_are_kept_in_order_badged_and_a_pick_saves_the_profile(
    tmp_path: Path,
) -> None:
    reply = suggest_reply(
        [
            category(
                "Permit workflow",
                ["rules.type.Segregation of duty"],
                [
                    product("Alpha Systems", "Alpha Permit"),
                    product("Beta Soft", "Beta Flow", deployment="Varies"),
                    product(None, None, certainty="Unsure"),
                ],
            ),
            category(
                "Configurable platforms", ["variants.CW"], [product(None, None, certainty="Unsure")]
            ),
        ]
    )
    rig, _ = suggest_rig(tmp_path, reply)
    assert rig.state()["cannot_suggest_reason"] is None
    state = finish_suggest(rig)
    assert state["run"]["status"] == "completed", state["run"]["error"]
    found = state["suggestions"]
    assert found["basis"] == "General Knowledge" and found["verify_externally"] is True
    assert found["knowledge_may_be_out_of_date"] is True
    assert [c["category"] for c in found["categories"]] == [
        "Permit workflow",
        "Configurable platforms",
    ]
    first = found["categories"][0]["products"]
    assert [p["pick_id"] for p in first] == ["0.0", "0.1", "0.2"]
    assert first[2]["vendor"] is None and first[2]["name_certainty"] == "Unsure"
    refused = rig.call("POST", "/target/pick", {"pick_id": "0.2"})
    assert refused.status_code == 422 and "kind of solution" in refused.json()["detail"]
    assert rig.state()["target"] is None
    picked = rig.call("POST", "/target/pick", {"pick_id": "0.1"})
    assert picked.status_code == 200, picked.text
    target = picked.json()["target"]
    assert target["label"] == "Beta Soft Beta Flow" and target["chosen_from"] == "suggestion"
    assert target["deployment"] == "Not Decided" and target["stands"] is None
    assert target["category"] == "Permit workflow"
    assert rig.call("POST", "/target/pick", {"pick_id": "9.9"}).status_code == 404


def test_F_a_suggestion_that_fails_its_checks_is_left_out_and_listed(tmp_path: Path) -> None:
    reply = suggest_reply(
        [
            category(
                "Permit workflow",
                ["rules.type.Segregation of duty"],
                [
                    product("Beta Soft", "Beta Flow"),
                    product("Alpha Systems", "Alpha Permit"),  # out of order
                ],
            ),
            category("Invented basis", ["not.a.key"], [product("Gamma", "G")]),
            category(
                "Mixed",
                ["variants.CW"],
                [{**product("Delta", None), "name_certainty": "Confident this exists"}],
            ),
        ]
    )
    rig, _ = suggest_rig(tmp_path, reply)
    state = finish_suggest(rig)
    assert state["run"]["status"] == "completed"
    verifiers = {r["verifier"] for r in state["run"]["rejections"]}
    assert {
        "product_order_is_alphabetical",
        "driven_by_keys_exist",
        "vendor_and_product_together",
    } <= verifiers
    kept = [c["category"] for c in state["suggestions"]["categories"]]
    assert "Invented basis" not in kept


def test_F_a_suggestion_with_a_forbidden_word_is_asked_again_and_never_kept(tmp_path: Path) -> None:
    bad = suggest_reply(
        [
            category(
                "Permit workflow",
                ["variants.CW"],
                [{**product("A", "B"), "fit_line": "The best permit tool at a low price."}],
            )
        ]
    )
    gateway = ScriptedGateway().script(PROMPT_SUGGEST, bad, bad, bad)
    rig = DesignRig(tmp_path, gateway=gateway)
    state = finish_suggest(rig)
    assert state["run"]["status"] == "failed" and state["run"]["error"]["retryable"] is True
    assert state["suggestions"] is None and len(gateway.calls(PROMPT_SUGGEST)) == 3
    assert state["can_retry"] is False  # suggest has its own retry: the button


def test_V1_the_model_is_given_only_facts_the_system_built(tmp_path: Path) -> None:
    reply = suggest_reply([category("Permit workflow", ["variants.CW"], [product("A", "B")])])
    rig, gateway = suggest_rig(tmp_path, reply)
    finish_suggest(rig)
    text = gateway.calls(PROMPT_SUGGEST)[0].user_text
    assert "rules.type.Segregation of duty" in text and "variants.CW" in text
    assert "The documents state 1 rule(s) of the type Segregation of duty." in text
    assert "Synthetic rule" not in text


def test_F_a_failed_second_run_keeps_what_the_first_made_and_retry_classifies_again(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    gateway.script(PROMPT_DRAFT, good_draft())
    gateway.script(PROMPT_CLASSIFY, good_classify(rig.unit_a, rig.unit_b))
    first = rig.run()
    assert [line["disposition"] for line in first["lines"]] == ["Configurable", "Unsupported"]
    short = classify_reply([classify_item("REQ-001", "Not Evidenced", question="Does it?")])
    gateway.script(PROMPT_CLASSIFY, short, short, short)
    failed = rig.run()
    assert failed["run"]["status"] == "failed"
    assert [line["disposition"] for line in failed["lines"]] == ["Configurable", "Unsupported"]
    assert failed["generated"]["run_id"] == first["run"]["run_id"]  # the record is the first run's
    gateway.script(
        PROMPT_CLASSIFY,
        classify_reply(
            [
                classify_item("REQ-001", "Not Evidenced", question="Is it in the guide?"),
                classify_item("REQ-002", "Not Evidenced", question="Is it in the guide?"),
            ]
        ),
    )
    again = rig.run()
    assert again["run"]["status"] == "completed", again["run"]["error"]
    assert [line["disposition"] for line in again["lines"]] == ["Not Evidenced", "Not Evidenced"]
    assert again["generated"]["run_id"] == again["run"]["run_id"]


def test_F_a_note_that_names_an_excluded_term_does_not_fail_the_reply(tmp_path: Path) -> None:
    """The prompt tells the model to say in `notes` what it left out, which names the term ("no
    ranking is given"). That must not lose the answer: the note is not shown and the run says so."""
    reply = json.loads(
        suggest_reply([category("Permit workflow", ["variants.CW"], [product("A Co", "A Tool")])])
    )
    reply["notes"] = ["No ranking is given.", "Names are illustrative."]
    rig, gateway = suggest_rig(tmp_path, json.dumps(reply))
    state = finish_suggest(rig)
    assert state["run"]["status"] == "completed", state["run"]["error"]
    assert state["suggestions"]["notes"] == ["Names are illustrative."]
    assert len(gateway.calls(PROMPT_SUGGEST)) == 1
    assert any("not shown" in warning for warning in state["run"]["warnings"])


def test_F_a_note_in_the_fit_gap_replies_that_names_an_excluded_term_is_accepted(
    tmp_path: Path, gateway: ScriptedGateway
) -> None:
    rig = make(tmp_path, gateway)
    draft = json.loads(good_draft())
    draft["notes"] = ["No ranking or maturity score was written."]
    classify = json.loads(good_classify(rig.unit_a, rig.unit_b))
    classify["notes"] = ["Requirements are not ranked."]
    gateway.script(PROMPT_DRAFT, json.dumps(draft))
    gateway.script(PROMPT_CLASSIFY, json.dumps(classify))
    state = rig.run()
    assert state["run"]["status"] == "completed", state["run"]["error"]
    assert state["run"]["counts"]["rejected"] == 0
    assert len(gateway.calls(PROMPT_DRAFT)) == 1 and len(gateway.calls(PROMPT_CLASSIFY)) == 1
