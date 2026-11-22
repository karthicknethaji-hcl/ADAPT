"""Design and validate, slice M7a (stories V1 to V6; spec 06 DSV-01, DSV-02, DSV-04 to DSV-07,
DSV-11 to DSV-19; M7 amendments A to D). No model runs in M7a: everything here is Deterministic. The
gateway is a fake and no test reaches the network. Everything is synthetic."""

from pathlib import Path
from typing import Any

import pytest

from tests.backend.design_support import TARGET_QUOTE, DesignRig
from tests.backend.test_discover_api import FOREIGN, ORIGIN
from tests.backend.test_discover_pages import make_pdf


@pytest.fixture
def rig(tmp_path: Path) -> DesignRig:
    return DesignRig(tmp_path)


def _sent(rig: DesignRig) -> None:
    rig.send_both()
    rig.choose_target()


def _live(tmp_path: Path, *, choose: bool = True) -> DesignRig:
    """A live initiative with two requirements and no target document."""
    rig = DesignRig(tmp_path).fresh()
    rig.add_requirements()
    if choose:
        assert rig.choose_target().status_code == 200
    return rig


def _document(rig: DesignRig, name: str, data: bytes) -> Any:
    return rig.client.post(
        rig.url("/documents"), params={"name": name}, content=data, headers=ORIGIN
    )


# --- V1 choose a target ---------------------------------------------------------------------------


def test_V1_a_fresh_design_screen_has_no_target_and_no_requirement(rig: DesignRig) -> None:
    state = rig.state()
    assert state["target"] is None and state["lines"] == [] and state["generated"] is None
    assert state["counts"]["requirements"] == 0 and state["counts"]["with_disposition"] == 0
    assert state["badge"] == "reference" and state["phase"]["chip"] == "In Progress"
    assert state["phase"]["version"] == "0.1" and state["phase"]["approved"] is False
    assert state["gate"]["can_confirm"] is False and state["suggestions"] is None


def test_V1_vendor_and_product_are_required_and_the_profile_is_saved(rig: DesignRig) -> None:
    assert rig.call("POST", "/target", {"vendor": "", "product": "x"}).status_code == 422
    assert rig.call("POST", "/target", {"vendor": "V", "product": " "}).status_code == 422
    response = rig.call(
        "POST",
        "/target",
        {
            "vendor": "Example Vendor",
            "product": "Example Product",
            "version": "2.1",
            "deployment": "Cloud",
            "stands": "Shortlisted",
        },
    )
    assert response.status_code == 200
    target = response.json()["target"]
    assert target["label"] == "Example Vendor Example Product"
    assert target["edition"] is None and target["version"] == "2.1"
    assert target["deployment"] == "Cloud" and target["stands"] == "Shortlisted"
    assert rig.state()["target"]["chosen_from"] == "entered"


def test_V1_a_change_of_target_is_kept_in_the_record(rig: DesignRig) -> None:
    rig.choose_target("A", "One")
    rig.choose_target("B", "Two")
    record: Any = rig.api.repository.read_records(rig.id, "design_target")
    assert [c["after"] for c in record["changes"]] == ["A One", "B Two"]
    assert record["changes"][1]["before"] == "A One"


# --- V5 requirements come from rules --------------------------------------------------------------


def test_V5_a_requirement_made_from_a_rule_arrives_with_no_recorded_disposition(
    rig: DesignRig,
) -> None:
    rig.send_both()
    state = rig.state()
    assert state["counts"]["requirements"] == 2 and state["counts"]["with_disposition"] == 0
    assert state["counts"]["not_recorded"] == 2
    line = state["lines"][0]
    assert line["req_id"] == "REQ-001" and line["fg_id"] == "FG-001"
    assert line["rule_id"] == "SD-01" and line["source_id"] and line["location"]
    assert line["disposition"] is None and line["gap_type"] is None
    assert line["target_source"] is None and line["needed"] is None
    assert line["today"] == "Synthetic rule quote"
    assert line["must_have"] == "proposed_yes" and line["must_have_word"] == "Yes (proposed)"
    assert state["counts"]["must_have_proposed"] == 2
    assert state["counts"]["must_have_open"] == ["REQ-001", "REQ-002"]


# --- V2 target documents --------------------------------------------------------------------------


def test_V2_the_recorded_target_documents_of_the_reference_are_listed_with_role_target(
    rig: DesignRig,
) -> None:
    state = rig.state()
    documents = state["documents"]
    assert sorted(d["id"] for d in documents) == ["1C", "SWIFT"]
    assert {d["role"] for d in documents} == {"Target"}
    assert {d["origin"] for d in documents} == {"reference"}
    assert next(d for d in documents if d["id"] == "1C")["units"] == 1
    assert next(d for d in documents if d["id"] == "SWIFT")["units"] == 0
    assert state["reading"] is None


def test_V2_a_target_document_is_listed_and_is_never_as_is_evidence(rig: DesignRig) -> None:
    discover_url = f"/api/initiatives/{rig.id}/discover"
    before = rig.client.get(discover_url).json()
    units = rig.api.repository.list_units(rig.id, "evidence_unit")
    response = _document(rig, "Target guide.pdf", make_pdf("Page one text.", "Page two text."))
    assert response.status_code == 201, response.text
    document = next(d for d in response.json()["documents"] if d["id"] == "T1")
    assert document["role"] == "Target" and document["pages"] == "2"
    assert document["origin"] == "design" and document["units"] is None
    after = rig.client.get(discover_url).json()
    assert [s["id"] for s in after["sources"]] == [s["id"] for s in before["sources"]]
    assert after["totals"] == before["totals"] and after["stale"] == before["stale"]
    assert rig.api.repository.list_units(rig.id, "evidence_unit") == units


def test_V2_the_same_file_twice_and_a_file_that_is_not_a_pdf_are_refused(rig: DesignRig) -> None:
    pdf = make_pdf("Only page.")
    first = _document(rig, "a.pdf", pdf)
    again = _document(rig, "b.pdf", pdf)
    junk = _document(rig, "c.pdf", b"not a pdf")
    assert first.status_code == 201 and again.status_code == 422 and junk.status_code == 422
    assert "T1" in again.json()["detail"]
    assert len(rig.state()["documents"]) == 3


def test_D_amendment_target_documents_never_change_the_as_is_sources(rig: DesignRig) -> None:
    sources = rig.api.repository.read_records(rig.id, "sources")
    _document(rig, "t.pdf", make_pdf("x y z"))
    assert rig.api.repository.read_records(rig.id, "sources") == sources
    stored: Any = rig.api.repository.read_records(rig.id, "target_sources")
    assert stored["sources"][0]["role"] == "Target" and stored["sources"][0]["id"] == "T1"


# --- V3 the fit-gap with no target document (amendment C) -----------------------------------------


def test_V3_with_no_target_document_every_line_is_not_evidenced_without_a_model(
    tmp_path: Path,
) -> None:
    rig = _live(tmp_path)
    state = rig.state()
    assert state["documents"] == [] and state["run_needs_model"] is False
    assert state["cannot_run_reason"] is None
    response = rig.call("POST", "/fitgap/run", {})
    assert response.status_code == 202, response.text
    done = response.json()
    assert done["run"] is None and done["generated"]["mode"] == "deterministic"
    assert done["generated"]["run_id"] is None
    assert done["generated_line"].endswith("no model run")
    assert done["counts"]["with_disposition"] == 2 and done["counts"]["not_evidenced"] == 2
    assert done["counts"]["must_have_open"] == []
    line = done["lines"][0]
    assert line["disposition"] == "Not Evidenced" and line["gap_type"] == "None"
    assert line["target_source"] == "None found"
    assert line["question"].startswith("What do the target")
    assert line["provenance"] == "Automated" and line["basis"] == "Inferred"
    assert rig.api.repository.list_runs(rig.id) == []
    assert len(rig.api.repository.list_units(rig.id, "fitgap_question")) == 2
    # Not Evidenced is a recorded disposition, so the gate is open (amendment C).
    assert done["gate"]["can_confirm"] is True and done["gate"]["blocker"] is None
    assert done["sample"]["agreement"] == "Not recorded" and done["sample"]["read"] == 0
    again = rig.call("POST", "/fitgap/run", {}).json()
    assert len(rig.api.repository.list_units(rig.id, "fitgap_question")) == 2
    assert again["counts"]["not_evidenced"] == 2


def test_V3_the_deterministic_path_leaves_a_persons_edit_alone(tmp_path: Path) -> None:
    rig = _live(tmp_path)
    rig.call("PATCH", "/lines/REQ-001", {"reason": "r", "disposition": "Configurable"})
    rig.call("POST", "/fitgap/run", {})
    assert rig.line("REQ-001")["disposition"] == "Configurable"
    assert rig.line("REQ-002")["disposition"] == "Not Evidenced"


def test_V3_run_the_fit_gap_says_why_it_cannot_start(tmp_path: Path) -> None:
    rig = DesignRig(tmp_path).fresh()
    assert "target" in rig.state()["cannot_run_reason"]
    rig.choose_target()
    assert "no requirement" in rig.state()["cannot_run_reason"]
    assert rig.call("POST", "/fitgap/run", {}).status_code == 409


# --- V4 review lines ------------------------------------------------------------------------------


def test_V4_an_edit_needs_a_reason_and_keeps_the_original_in_history(rig: DesignRig) -> None:
    _sent(rig)
    no_reason = rig.call(
        "PATCH",
        "/lines/REQ-001",
        {"reason": " ", "disposition": "Configurable", "gap_type": "None"},
    )
    assert no_reason.status_code == 422 and "reason" in no_reason.json()["detail"].lower()
    saved = rig.call(
        "PATCH",
        "/lines/REQ-001",
        {"reason": "Checked the guide", "disposition": "Configurable", "gap_type": "None"},
    )
    assert saved.status_code == 200, saved.text
    line = saved.json()["line"]
    assert line["disposition"] == "Configurable" and line["edited"] is True
    assert line["basis"] == "Added by you" and line["provenance"] == "Edited"
    assert line["target_source"] == "Not recorded"
    history = saved.json()["history"]
    assert history[-1]["note"] == "Checked the guide" and "fit_gap" in history[-1]["changes"]
    stored = rig.api.repository.get_unit(rig.id, "requirement", "REQ-001")
    assert stored.history[-1].before == {"fit_gap": {"disposition": None}, "edited": False}


def test_V4_unsupported_is_saved_only_with_a_verified_quote(rig: DesignRig) -> None:
    _sent(rig)
    unit = rig.add_target_unit()
    body: dict[str, Any] = {"reason": "r", "disposition": "Unsupported", "gap_type": "Feature"}
    no_quote = rig.call("PATCH", "/lines/REQ-001", body)
    assert no_quote.status_code == 422 and "quote" in no_quote.json()["detail"]
    assert rig.line("REQ-001")["disposition"] is None
    wrong = rig.call(
        "PATCH",
        "/lines/REQ-001",
        {**body, "cite_unit_ids": [unit], "trigger_words": ["permit shall"]},
    )
    assert wrong.status_code == 422 and "words" in wrong.json()["detail"]
    ok = rig.call(
        "PATCH",
        "/lines/REQ-001",
        {**body, "cite_unit_ids": [unit], "trigger_words": ["does not support"]},
    )
    assert ok.status_code == 200, ok.text
    line = ok.json()["line"]
    assert line["disposition"] == "Unsupported" and line["target_source"] == "1C, page 9"
    assert line["target_units"][0]["quote"] == TARGET_QUOTE


def test_V4_a_unit_that_does_not_say_cannot_cannot_make_a_line_unsupported(
    rig: DesignRig,
) -> None:
    _sent(rig)
    unit = rig.add_target_unit("The target keeps a log of every permit issued.")
    response = rig.call(
        "PATCH",
        "/lines/REQ-001",
        {
            "reason": "r",
            "disposition": "Unsupported",
            "gap_type": "Feature",
            "cite_unit_ids": [unit],
            "trigger_words": ["keeps a log"],
        },
    )
    assert response.status_code == 422 and "so many words" in response.json()["detail"]


def test_V4_a_unit_from_the_as_is_side_cannot_be_cited(rig: DesignRig) -> None:
    _sent(rig)
    units = rig.api.repository.list_units(rig.id, "evidence_unit")
    as_is = next(u for u in units if u.source_id != "1C")
    response = rig.call(
        "PATCH",
        "/lines/REQ-001",
        {
            "reason": "r",
            "disposition": "Configurable",
            "gap_type": "None",
            "cite_unit_ids": [as_is.id],
            "trigger_words": ["x"],
        },
    )
    assert response.status_code == 422 and "target documents" in response.json()["detail"]


def test_V4_a_gap_type_must_go_with_the_disposition(rig: DesignRig) -> None:
    _sent(rig)
    response = rig.call(
        "PATCH",
        "/lines/REQ-001",
        {"reason": "r", "disposition": "Local Process Change", "gap_type": "None"},
    )
    assert response.status_code == 422 and "gap type" in response.json()["detail"]
    ok = rig.call(
        "PATCH",
        "/lines/REQ-001",
        {"reason": "r", "disposition": "Local Process Change", "gap_type": "Migration Blocker"},
    )
    assert ok.status_code == 200 and ok.json()["line"]["gap_type"] == "Migration Blocker"
    bad = rig.call("PATCH", "/lines/REQ-001", {"reason": "r", "gap_type": "Made Up"})
    assert bad.status_code == 422


def test_V4_not_evidenced_adds_a_question_and_a_fit_takes_it_away(rig: DesignRig) -> None:
    _sent(rig)
    rig.call("PATCH", "/lines/REQ-002", {"reason": "r", "disposition": "Not Evidenced"})
    assert len(rig.api.repository.list_units(rig.id, "fitgap_question")) == 1
    assert rig.line("REQ-002")["question"].startswith("What do the target documents say")
    rig.call("PATCH", "/lines/REQ-002", {"reason": "r2", "disposition": "Configurable"})
    assert rig.api.repository.list_units(rig.id, "fitgap_question") == []


def test_V4_must_have_and_the_requirement_words_can_be_changed_with_a_reason(
    rig: DesignRig,
) -> None:
    _sent(rig)
    response = rig.call(
        "PATCH",
        "/lines/REQ-001",
        {"reason": "client said so", "must_have": "no", "description": "New words for it"},
    )
    assert response.status_code == 200
    line = response.json()["line"]
    assert line["must_have_word"] == "No (proposed)" and line["description"] == "New words for it"
    unset = rig.call("PATCH", "/lines/REQ-001", {"reason": "r", "must_have": "not_recorded"})
    assert unset.json()["line"]["must_have_word"] == "Not recorded"
    assert rig.call("PATCH", "/lines/REQ-001", {"reason": "same"}).status_code == 409


def test_V4_delete_removes_the_requirement_and_its_line_and_the_id_is_never_reused(
    rig: DesignRig,
) -> None:
    _sent(rig)
    response = rig.call("POST", "/requirements/REQ-002/delete", {"reason": "not needed"})
    assert response.status_code == 200
    assert [row["req_id"] for row in response.json()["lines"]] == ["REQ-001"]
    assert rig.call("GET", "/lines/REQ-002").status_code == 404
    assert rig.call("POST", "/requirements/REQ-002/delete", {}).status_code == 404
    # its rule is free again, and the new requirement has a new id
    sent = rig.send_rule("LG-01")
    assert sent.status_code in (200, 201) and sent.json()["id"] == "REQ-003"
    assert [row["req_id"] for row in rig.state()["lines"]] == ["REQ-001", "REQ-003"]


def test_V4_the_details_of_a_line_say_where_it_sits_and_what_the_source_says(
    rig: DesignRig,
) -> None:
    _sent(rig)
    details = rig.call("GET", "/lines/REQ-001").json()
    assert details["line"]["req_id"] == "REQ-001"
    assert details["as_is"] == "Synthetic rule quote" and details["history"] == []
    assert details["sources_say"] == ["Synthetic rule quote"]
    assert [u["unit_id"] for u in details["citable"]] == ["EU-1C-001-01"]


# --- V6 confirm -----------------------------------------------------------------------------------


def test_V6_confirm_is_blocked_with_the_reason_and_names_the_open_must_have(
    rig: DesignRig,
) -> None:
    refused = rig.call("POST", "/confirm")
    assert refused.status_code == 409 and "target" in refused.json()["detail"]
    rig.send_both()
    rig.choose_target()
    assert rig.call("POST", "/confirm").status_code == 409
    state = rig.state()
    assert state["gate"]["can_confirm"] is False
    assert state["counts"]["must_have_open"] == ["REQ-001", "REQ-002"]


def test_V6_a_must_have_with_no_disposition_blocks_the_gate_and_is_named(tmp_path: Path) -> None:
    rig = _live(tmp_path)
    rig.call("POST", "/fitgap/run", {})
    # a requirement put back with no disposition is a Must-Have with none: the gate names it
    rig.add_requirements(1)
    blocked = rig.call("POST", "/confirm")
    assert blocked.status_code == 409
    assert blocked.json()["detail"] == (
        "REQ-001 is a Must-Have with no recorded disposition. Nothing was changed."
    )
    assert rig.state()["gate"]["blocker"] == blocked.json()["detail"].removesuffix(
        " Nothing was changed."
    )


def test_V6_confirm_freezes_a_version_with_a_record_and_a_frozen_version_refuses_changes(
    tmp_path: Path,
) -> None:
    rig = _live(tmp_path)
    blocked = rig.call("POST", "/confirm")
    assert blocked.status_code == 409 and "not been made" in blocked.json()["detail"]
    rig.call("POST", "/fitgap/run", {})
    state = rig.call("POST", "/confirm").json()
    assert state["phase"]["approved"] is True and state["phase"]["frozen"] is True
    assert state["phase"]["chip"] == "Confirmed, Version 0.1"
    record = state["phase"]["record"]
    assert record["version"] == "0.1" and record["confirmed_by"] == "local"
    assert record["counts"]["requirements"] == 2 and record["counts"]["not_evidenced"] == 2
    assert record["mode"] == "live" and record["discover_version"] == "Not recorded"
    assert record["checks_run"] and record["not_built"]
    frozen = state["phase"]["frozen_sentence"]
    assert frozen == (
        "Design and Validate version 0.1 is confirmed and frozen. Open version 0.2 to change it."
    )
    edit = rig.call("PATCH", "/lines/REQ-001", {"reason": "r", "must_have": "no"})
    assert edit.status_code == 409 and edit.json()["detail"] == frozen
    assert rig.call("POST", "/target", {"vendor": "a", "product": "b"}).status_code == 409
    assert rig.call("POST", "/requirements/REQ-001/delete", {}).status_code == 409
    assert rig.call("POST", "/confirm").status_code == 409
    assert _document(rig, "x.pdf", make_pdf("a b")).status_code == 409
    opened = rig.call("POST", "/open-next-version").json()
    assert opened["phase"]["draft"] == "0.2" and opened["phase"]["frozen"] is False
    assert opened["phase"]["chip"] == "Draft, Version 0.2"
    edited = rig.call("PATCH", "/lines/REQ-001", {"reason": "r", "must_have": "no"})
    assert edited.status_code == 200
    assert rig.call("POST", "/open-next-version").status_code == 409
    second = rig.call("POST", "/confirm").json()
    assert second["phase"]["record"]["version"] == "0.2"
    stored: Any = rig.api.repository.read_records(rig.id, "design_versions")
    assert len(stored["versions"]) == 2


def test_V6_a_change_of_target_after_the_run_marks_the_fit_gap_stale(tmp_path: Path) -> None:
    rig = _live(tmp_path)
    rig.call("POST", "/fitgap/run", {})
    assert rig.state()["stale"] == {"stale": False, "reasons": []}
    rig.choose_target("Other Vendor", "Other Product")
    stale = rig.state()["stale"]
    assert stale["stale"] is True and "Other Vendor Other Product" in stale["reasons"][0]


def test_V6_home_shows_the_target_chosen_and_the_confirmed_fit_gap(tmp_path: Path) -> None:
    rig = _live(tmp_path, choose=False)

    def phases() -> list[str]:
        body = rig.client.get("/api/initiatives").json()
        return list(next(e for e in body["initiatives"] if e["id"] == rig.id)["phases"])

    assert phases()[2] == "todo"
    rig.choose_target()
    assert phases()[2] == "current"
    rig.call("POST", "/fitgap/run", {})
    rig.call("POST", "/confirm")
    assert phases()[2] == "done"


# --- guards ---------------------------------------------------------------------------------------


def test_USR05_every_design_write_is_refused_without_the_apps_own_origin(rig: DesignRig) -> None:
    writes = [
        ("POST", "/target", {"vendor": "a", "product": "b"}),
        ("POST", "/target/pick", {"pick_id": "0.0"}),
        ("POST", "/suggest", None),
        ("PATCH", "/lines/REQ-001", {"reason": "r"}),
        ("POST", "/requirements/REQ-001/delete", {}),
        ("POST", "/fitgap/run", {}),
        ("POST", "/confirm", None),
        ("POST", "/open-next-version", None),
    ]
    for method, tail, body in writes:
        assert rig.call(method, tail, body, headers=FOREIGN).status_code == 403, (method, tail)
        assert rig.call(method, tail, body, headers={}).status_code == 403, (method, tail)


def test_D_an_initiative_that_does_not_exist_is_a_404(rig: DesignRig) -> None:
    assert rig.client.get(rig.url("", "ini-0000ffff")).status_code == 404
