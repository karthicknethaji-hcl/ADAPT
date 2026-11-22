"""Regression tests for the M8 review findings (stories L1, L2, L3, O1): each one fails on the code
as first built and passes on the fix. Synthetic data only; no model, no network."""

import csv
import io
import zipfile
from pathlib import Path
from typing import Any

import pytest
from docx import Document

from deliverables import datasets, previews
from deliverables.datasets import Built, Cover, Sheet
from deliverables.docx_out import build_docx
from deliverables.files import build_csv_zip, build_xlsx
from frame.errors import PdfFailed
from repository.errors import RecordUnreadable
from tests.backend.design_support import DesignRig
from tests.backend.helpers import make_unit
from tests.backend.test_deliverable_downloads import _cover, _download, _sheets
from tests.backend.test_deliverables import _get, _made, _rows
from tests.backend.test_discover_api import ORIGIN

NOT_RECORDED = "Not recorded"


@pytest.fixture
def rig(tmp_path: Path) -> DesignRig:
    return DesignRig(tmp_path)


def _confirm_map(rig: DesignRig) -> None:
    response = rig.client.post(f"/api/initiatives/{rig.id}/frame/baseline", headers=ORIGIN)
    assert response.status_code == 200, response.text


# --- the capability map through the list (a gap the spec check found) ---------------------------


def test_L2_the_map_downloads_through_the_list_once_the_baseline_is_confirmed(
    rig: DesignRig,
) -> None:
    assert _rows(rig)["map"]["ready"] is False  # decision D-20: a baseline first, as in M4
    _confirm_map(rig)
    rows = _rows(rig)
    assert rows["map"]["ready"] is True
    assert [f["id"] for f in rows["map"]["formats"]] == ["xlsx", "pdf"]
    for fmt, media in (("xlsx", "spreadsheetml"), ("pdf", "pdf")):
        response = _download(rig, "map", fmt)
        assert response.status_code == 200, response.text
        assert media in response.headers["content-type"]
        assert f".{fmt}" in response.headers["content-disposition"]
    sheets = _sheets(_download(rig, "map", "xlsx").content)
    assert "Model" in sheets and "About" in sheets


def test_L2_download_all_includes_the_confirmed_map(rig: DesignRig) -> None:
    _confirm_map(rig)
    response = rig.client.get(f"/api/initiatives/{rig.id}/deliverables/download-all")
    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        manifest = list(csv.reader(io.StringIO(archive.read("MANIFEST.csv").decode("utf-8-sig"))))
    row = next(r for r in manifest if r[0] == "Capability Map")
    assert row[2] == "Included" and row[1].endswith(".xlsx")


# --- finding 1: a Frame failure is a plain message, and Download All lists it as skipped -------


def test_L2_a_map_pdf_that_cannot_be_made_is_a_plain_message_not_a_server_error(
    rig: DesignRig, monkeypatch: pytest.MonkeyPatch
) -> None:
    _confirm_map(rig)

    def refuse(_: str) -> Any:
        raise PdfFailed

    monkeypatch.setattr(rig.api.app.state.frame, "export_pdf", refuse)
    response = _download(rig, "map", "pdf")
    assert response.status_code == 500
    assert "The PDF could not be made" in response.text and "Nothing was changed" in response.text


def test_L2_one_failing_deliverable_is_skipped_with_its_reason_and_the_rest_are_kept(
    rig: DesignRig, monkeypatch: pytest.MonkeyPatch
) -> None:
    _confirm_map(rig)

    def refuse(_: str) -> Any:
        raise PdfFailed

    monkeypatch.setattr(rig.api.app.state.frame, "export_xlsx", refuse)
    response = rig.client.get(f"/api/initiatives/{rig.id}/deliverables/download-all")
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        manifest = list(csv.reader(io.StringIO(archive.read("MANIFEST.csv").decode("utf-8-sig"))))
    skipped = next(r for r in manifest if r[0] == "Capability Map")
    assert skipped[2] == "Skipped" and "could not be made" in skipped[3]
    assert any(r[2] == "Included" for r in manifest[1:])


def test_L2_the_download_all_file_name_has_no_version_part_it_does_not_have(
    tmp_path: Path,
) -> None:
    made = _made(tmp_path)
    response = made.client.get(f"/api/initiatives/{made.id}/deliverables/download-all")
    assert response.headers["content-disposition"].endswith('_All-deliverables.zip"')


def test_L2_a_format_written_in_capitals_is_refused_in_plain_words(rig: DesignRig) -> None:
    response = _download(rig, "sources", "XLSX")
    assert response.status_code == 409 and "Nothing was made" in response.text


# --- finding 2: counts on the cover equal the rows in the file ----------------------------------


def test_L2_the_steps_cover_counts_the_rejected_steps_so_the_rows_add_up(rig: DesignRig) -> None:
    response = _download(rig, "steps", "xlsx")
    assert response.status_code == 200
    cover = _cover(response.content)
    rows = len(_sheets(response.content)["Steps"]) - 1
    assert cover["Steps"] + cover["Rejected steps"] == rows


def test_L2_the_roles_cover_says_how_many_lines_the_raci_sheet_has(rig: DesignRig) -> None:
    response = _download(rig, "roles", "xlsx")
    cover = _cover(response.content)
    sheets = _sheets(response.content)
    assert cover["Lines in the RACI sheet"] == len(sheets["RACI"]) - 1
    assert len({row[0] for row in sheets["RACI"][1:]}) == cover["RACI rows"]


# --- finding 3: a read that failed is not "nothing needs you" ---------------------------------


def test_O1_an_unreadable_discover_state_is_said_not_shown_as_nothing_waiting(
    rig: DesignRig, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unreadable(_: str) -> Any:
        raise RecordUnreadable("discover/state.json", "its content does not fit the expected shape")

    monkeypatch.setattr(rig.api.app.state.deliverables._discover, "state", unreadable)
    overview = _get(rig, "overview")
    assert any("Discover could not be read" in line for line in overview["not_evaluated"])


# --- finding 5: ready means the download can be made -----------------------------------------


def test_L1_evidence_without_a_process_map_makes_no_steps_or_process_map_deliverable(
    rig: DesignRig,
) -> None:
    fresh = rig.fresh()
    fresh.api.repository.put_unit(fresh.id, make_unit(id="EU-1", kind="evidence_unit"))
    rows = _rows(fresh)
    for key in ("steps", "process", "coverage"):
        assert rows[key]["ready"] is False and rows[key]["exists"] is False, key
    assert rows["items"]["exists"] is True


# --- the six decisions of spec 07 5.2 ---------------------------------------------------------


def test_O1_a_must_have_requirement_with_no_disposition_is_a_decision_that_goes_to_the_fit_gap(
    rig: DesignRig,
) -> None:
    fresh = rig.fresh()
    fresh.add_requirements()
    decisions = _get(fresh, "overview")["decisions"]
    assert {
        "text": "1 Must-Have requirement has no disposition",
        "path": "design?tab=fitgap",
    } in decisions


def test_O1_a_fit_gap_ready_to_confirm_is_a_decision(tmp_path: Path) -> None:
    made = _made(tmp_path)
    decisions = _get(made, "overview")["decisions"]
    assert {"text": "Confirm the fit-gap", "path": "design?tab=fitgap"} in decisions


def test_O1_an_approvable_baseline_is_a_decision_that_goes_to_discover(rig: DesignRig) -> None:
    decisions = _get(rig, "overview")["decisions"]
    assert {"text": "Approve the Process Map baseline", "path": "discover"} in decisions
    assert {"text": "Confirm the baseline", "path": "frame"} in decisions


# --- findings 6, 7, 8: safe text, never an empty cell ----------------------------------------


def _built(*cells: str) -> Built:
    cover = Cover("I", "T", "0.1", "Draft", "Deterministic", "Live", NOT_RECORDED, (), "L", None)
    return Built(cover, (Sheet("Data", ("Value",), tuple((cell,) for cell in cells)),))


def test_L2_a_csv_text_that_starts_with_a_control_or_space_then_a_formula_sign_is_defused() -> None:
    built = _built("\t=1+1", " =2", "\r@x", "\x00=3")
    with zipfile.ZipFile(io.BytesIO(build_csv_zip(built, "s"))) as archive:
        text = archive.read("s_Data.csv").decode("utf-8-sig")
    lines = [line for line in text.splitlines()[1:] if line]
    assert all(line.startswith("'") or line.startswith("\"'") for line in lines), lines


def test_L2_characters_that_xml_cannot_hold_never_stop_a_file_from_being_made() -> None:
    built = _built("bad ￿ char", "lone \ud800 surrogate", "plain")
    assert build_xlsx(built)
    document = Document(io.BytesIO(build_docx(built)))
    assert document.tables
    with zipfile.ZipFile(io.BytesIO(build_csv_zip(built, "s"))) as archive:
        assert archive.read("s_Data.csv")


def test_L2_a_blank_free_text_cell_reads_not_recorded_in_every_sheet() -> None:
    from frame.models import CapabilityNode, NodeSource

    node = CapabilityNode(
        id="1",
        level=1,
        name="  ",
        parent_id=None,
        why=None,
        status="proposed",
        origin="generated",
        basis="Stated",
        provenance="Automated",
        verification="Not recorded",
        source=NodeSource(kind="run", ref="r1"),
    )
    sheet = datasets.hierarchy([node])
    assert sheet.rows[0][2] == NOT_RECORDED


# --- RDM-03: the wording at one requirement ---------------------------------------------------


def test_L3_one_requirement_feeds_the_feature_list_in_the_singular() -> None:
    from tests.backend.test_deliverables import _line

    one = previews.deliver("i", "n", None, [_line("REQ-001", "Standard Fit")])
    many = previews.deliver("i", "n", None, [_line("REQ-001", None), _line("REQ-002", None)])
    assert one.release_plan[2].value == "1 requirement feeds the feature list"
    assert many.release_plan[2].value == "2 requirements feed the feature list"
