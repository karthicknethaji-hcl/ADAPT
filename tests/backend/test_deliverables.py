"""Tests for the Overview, Deliverables, Decide and Deliver reads (spec 07; stories O1, L1, L3, H;
M8). The synthetic reference initiative is loaded by the real loader behind the real app. Every
fact on screen is derived from stored data; nothing here calls a model or the network."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from deliverables import previews
from deliverables.catalog import CATALOG
from deliverables.rows import NO_FORMAT
from tests.backend.design_support import DesignRig
from tests.backend.test_discover_api import ORIGIN


@pytest.fixture
def rig(tmp_path: Path) -> DesignRig:
    return DesignRig(tmp_path)


def _get(rig: DesignRig, tail: str, initiative_id: str | None = None) -> dict[str, Any]:
    response = rig.client.get(f"/api/initiatives/{initiative_id or rig.id}/{tail}")
    assert response.status_code == 200, response.text
    return dict(response.json())


def _made(tmp_path: Path) -> DesignRig:
    """A live initiative with two requirements, a chosen target and a fit-gap made without a
    target document (no model run)."""
    made = DesignRig(tmp_path).fresh()
    made.add_requirements()
    assert made.choose_target().status_code == 200
    assert made.call("POST", "/fitgap/run", {}).status_code == 202
    return made


def _rows(rig: DesignRig, initiative_id: str | None = None) -> dict[str, dict[str, Any]]:
    state = _get(rig, "deliverables", initiative_id)
    return {row["key"]: row for row in state["rows"]}


# --- L1: the list ------------------------------------------------------------------------------


def test_L1_the_list_has_the_fourteen_deliverables_in_the_order_of_the_prototype(
    rig: DesignRig,
) -> None:
    state = _get(rig, "deliverables")
    names = [row["name"] for row in state["rows"]]
    assert names == [spec.name for spec in CATALOG] and len(names) == 14
    assert [row["phase_name"] for row in state["rows"]].count("Frame") == 2
    roles = next(row for row in state["rows"] if row["name"] == "Roles and RACI Matrix")
    assert roles["phase_name"] == "Discover" and roles["open_path"] == "discover?tab=roles"


def test_L1_a_deliverable_not_created_says_so_and_why_download_is_off(rig: DesignRig) -> None:
    rows = _rows(rig.fresh())
    target = rows["target"]
    assert target["status"] == "Not Created Yet" and target["contents"] is None
    assert target["exists"] is False and target["ready"] is False
    assert target["reason"] == "Needs: a chosen target" and target["formats"] == []
    assert target["open_enabled"] is False


def test_L3_business_case_and_roadmap_are_upcoming_with_no_format(rig: DesignRig) -> None:
    rows = _rows(rig)
    for key in ("business_case", "roadmap"):
        assert rows[key]["status"] == "Upcoming" and rows[key]["reason"] == NO_FORMAT
        assert rows[key]["output_type"] == "Not recorded"
        assert rows[key]["ready"] is False and rows[key]["open_enabled"] is True


def test_L1_in_this_version_a_row_offers_only_formats_that_have_a_builder(rig: DesignRig) -> None:
    from deliverables import available

    for key, row in _rows(rig).items():
        spec = next(s for s in CATALOG if s.key == key)
        offered = [f["id"] for f in row["formats"]]
        assert all(
            fmt in spec.formats and fmt in available.AVAILABLE.get(key, ()) for fmt in offered
        )


def test_L1_the_reference_initiative_lists_what_is_recorded_with_counts(rig: DesignRig) -> None:
    rows = _rows(rig)
    assert rows["map"]["exists"] is True and rows["map"]["status"] == "Supplied, not confirmed"
    assert rows["map"]["ready"] is False and rows["map"]["reason"] == "Needs: a confirmed baseline"
    assert rows["sources"]["status"] == "Recorded" and rows["sources"]["ready"] is True
    assert rows["steps"]["status"] == "Draft" and rows["steps"]["contents"].endswith("steps")
    assert rows["roles"]["exists"] is True
    # a live-only artefact the reference does not hold is not made up
    assert rows["fitgap"]["status"] == "Not Created Yet"
    assert rows["requirements"]["contents"] is None


def test_L1_output_types_come_from_the_pipeline_contract(rig: DesignRig) -> None:
    rows = _rows(rig)
    assert rows["map"]["output_type"] == "Deterministic"  # a supplied map is loaded by code
    assert rows["sources"]["output_type"] == "Deterministic"
    assert rows["steps"]["output_type"] == "Augmented LLM workflow"
    assert rows["roles"]["output_type"] == "Augmented LLM workflow"
    assert rows["items"]["output_type"] == "Gen AI"


def test_L1_workshop_questions_has_no_draft_status_without_a_recorded_state(rig: DesignRig) -> None:
    rows = _rows(rig.fresh())
    assert rows["questions"]["status"] == "Not Created Yet"
    assert all(row["status"] != "Draft" for row in rows.values())


# --- the fit-gap rows follow the Design screen -------------------------------------------------


def test_L1_fit_gap_and_requirements_equal_the_counts_on_the_design_screen(
    tmp_path: Path,
) -> None:
    rig = _made(tmp_path)
    design = rig.state()
    rows = _rows(rig)
    assert rows["fitgap"]["contents"] == f"{len(design['lines'])} lines"
    assert rows["requirements"]["contents"] == f"{design['counts']['requirements']} requirements"
    assert rows["fitgap"]["status"] == "Draft v0.1" and rows["fitgap"]["ready"] is True
    assert rows["fitgap"]["stale"] == "current"
    assert rows["fitgap"]["output_type"] == "Deterministic"  # made without a target document


# --- H: Home and the Overview read one derivation ---------------------------------------------


def test_H_home_counts_the_ready_deliverables_the_list_shows(tmp_path: Path) -> None:
    rig = _made(tmp_path)
    ready = sum(1 for row in _rows(rig).values() if row["ready"])
    listing = rig.client.get("/api/initiatives").json()
    entry = next(e for e in listing["initiatives"] if e["id"] == rig.id)
    assert entry["deliverables"] == ready and ready > 0
    assert _get(rig, "deliverables")["ready_count"] == ready


def test_H_a_new_initiative_has_no_ready_deliverable_and_no_recorded_count(rig: DesignRig) -> None:
    fresh = rig.fresh()
    assert _get(fresh, "deliverables")["ready_count"] == 0
    overview = _get(fresh, "overview")
    assert overview["next_action"]["title"] == "Generate the capability map"
    assert {line["label"]: line["value"] for line in overview["counts"]} == {
        "Capability Map": None,
        "As-Is Sources": None,
        "Process Steps": None,
        "Open Items": None,
    }
    assert overview["decisions"] == [] and overview["activity"] == []


# --- O1: the Overview --------------------------------------------------------------------------


def test_O1_the_overview_agrees_with_home_on_phases_and_the_next_action(rig: DesignRig) -> None:
    listing = rig.client.get("/api/initiatives").json()
    entry = next(e for e in listing["initiatives"] if e["id"] == rig.id)
    overview = _get(rig, "overview")
    assert overview["next_action"]["title"] == entry["next"] == "Confirm the baseline"
    shown = [item["state"] for item in overview["pipeline"]]
    expected = {"done": "done", "current": "current", "supplied": "current", "todo": "todo"}
    assert shown[:3] == [expected[p] for p in entry["phases"][:3]]
    assert shown[3:] == ["upcoming", "upcoming"]
    assert [item["name"] for item in overview["pipeline"]] == [
        "Frame",
        "Discover",
        "Design and Validate",
        "Decide",
        "Deliver",
    ]
    assert overview["pipeline"][0]["status"] == "Supplied, not confirmed"


def test_O1_a_decision_waiting_is_listed_with_the_place_it_is_made(rig: DesignRig) -> None:
    overview = _get(rig, "overview")
    assert {"text": "Confirm the baseline", "path": "frame"} in overview["decisions"]


def test_O1_a_count_that_was_not_produced_reads_not_recorded(rig: DesignRig) -> None:
    counts = {line["label"]: line["value"] for line in _get(rig.fresh(), "overview")["counts"]}
    assert counts["Process Steps"] is None and counts["Open Items"] is None


def test_O1_recent_activity_lists_the_latest_changes_with_a_time(tmp_path: Path) -> None:
    rig = _made(tmp_path)
    activity = _get(rig, "overview")["activity"]
    assert activity and len(activity) <= 5
    assert any(item["text"] == "Made the fit-gap" for item in activity)
    assert [item["at"] for item in activity] == sorted((i["at"] for i in activity), reverse=True)
    assert all(item["at"].endswith("Z") for item in activity)


# --- L3: the stubs -----------------------------------------------------------------------------


def test_L3_decide_shows_the_upcoming_template_and_never_a_figure(rig: DesignRig) -> None:
    decide = _get(rig, "decide")
    assert "Nothing here is generated or saved in this version" in decide["banner"]
    assert [row["title"] for row in decide["rows"]] == [
        "Problem and Objectives",
        "Options Considered",
        "Costs and Effort",
        "Benefits",
        "Risks and Dependencies",
        "Recommendation",
        "Approvals",
    ]
    pulled = {line["label"]: line["value"] for line in decide["pulled"]}
    assert pulled["Cost and Effort"] is None and pulled["Benefits"] is None
    assert pulled["Initiative"] == decide["name"]
    assert {row["chip"] for row in decide["rows"]} <= {
        "From Earlier Phases",
        "Input Needed",
        "Pending Your Decision",
        "Not Started",
    }


@dataclass(frozen=True)
class _Line:
    req_id: str
    description: str
    disposition: str | None
    question: str | None


def _line(req_id: str, disposition: str | None, question: str | None = None) -> _Line:
    return _Line(req_id, f"Synthetic {req_id}", disposition, question)


def test_L3_cards_land_by_disposition_and_unplaced_ones_never_default_to_later() -> None:
    state = previews.deliver(
        "ini-1",
        "Synthetic",
        None,
        [
            _line("REQ-001", "Standard Fit"),
            _line("REQ-002", "Configurable"),
            _line("REQ-003", "Local Process Change"),
            _line("REQ-004", "Unsupported", "Who decides?"),
            _line("REQ-005", "Not Evidenced"),
            _line("REQ-006", None),
        ],
    )
    placed = {c.key: [card.id for card in c.cards] for c in state.columns}
    assert placed == {
        "now": ["REQ-001"],
        "next": ["REQ-002", "REQ-003"],
        "later": ["REQ-004", "REQ-005"],
        "unplaced": ["REQ-006"],
    }
    later = next(c for c in state.columns if c.key == "later")
    assert later.cards[0].text == "Unsupported. Who decides?"
    assert next(c for c in state.columns if c.key == "now").cards[0].text == "Standard Fit."
    assert state.from_requirements is True and "Proposed mapping" in state.mapping_note


def test_L3_with_no_requirement_the_columns_are_empty_and_the_plan_is_not_recorded(
    rig: DesignRig,
) -> None:
    deliver = _get(rig, "deliver")
    assert all(column["cards"] == [] for column in deliver["columns"])
    assert deliver["from_requirements"] is False
    plan = {line["label"]: line["value"] for line in deliver["release_plan"]}
    assert plan == {
        "Release Dates": None,
        "Team and Owners": None,
        "Features in Scope": None,
    }


def test_L3_the_stub_pages_hold_no_action_that_saves_or_generates(rig: DesignRig) -> None:
    for path in ("decide", "deliver"):
        response = rig.client.post(f"/api/initiatives/{rig.id}/{path}", json={}, headers=ORIGIN)
        assert response.status_code in (404, 405)


# --- the language guard ------------------------------------------------------------------------


def test_FND_08_no_file_of_the_package_uses_a_banned_claim() -> None:
    root = Path(__file__).resolve().parents[2] / "backend" / "deliverables"
    banned = ("validated", "generated by the product")
    for path in root.glob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        for word in banned:
            assert word not in text, f"{path.name} says {word!r}"
