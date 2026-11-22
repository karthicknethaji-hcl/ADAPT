"""Tests for the downloads of the Deliverables list (spec 07 DLV-05 to DLV-09; story L2; M8b).

The synthetic reference initiative and a live one are made behind the real app. A file is read back
with openpyxl or zipfile and checked against the counts the API gives for the same screen. Nothing
here calls a model or the network."""

import csv
import io
import zipfile
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook  # type: ignore[import-untyped]

from deliverables.datasets import UNIT_COLUMNS, Built, Cover, Sheet
from deliverables.files import build_csv_zip, build_xlsx
from deliverables.names import file_name, slug, version_part
from tests.backend.design_support import DesignRig
from tests.backend.test_deliverables import _made

NOT_RECORDED = "Not recorded"


@pytest.fixture
def rig(tmp_path: Path) -> DesignRig:
    return DesignRig(tmp_path)


def _download(rig: DesignRig, key: str, fmt: str, initiative_id: str | None = None) -> Any:
    return rig.client.get(
        f"/api/initiatives/{initiative_id or rig.id}/deliverables/{key}/download",
        params={"format": fmt},
    )


def _sheets(content: bytes) -> dict[str, list[list[Any]]]:
    workbook = load_workbook(io.BytesIO(content))
    return {
        sheet.title: [list(row) for row in sheet.iter_rows(values_only=True)]
        for sheet in workbook.worksheets
    }


def _cover(content: bytes) -> dict[str, Any]:
    return {row[0]: row[1] for row in _sheets(content)["Cover"] if row[0] is not None}


# --- L2: one file ------------------------------------------------------------------------------


def test_L2_a_fit_gap_workbook_states_what_it_is_and_its_counts_equal_the_screen(
    tmp_path: Path,
) -> None:
    made = _made(tmp_path)
    response = _download(made, "fitgap", "xlsx")
    assert response.status_code == 200, response.text
    cover = _cover(response.content)
    assert cover["Initiative"] == "Synthetic loans" and cover["Deliverable"] == "Fit-Gap Analysis"
    assert cover["Status"] == "Draft v0.1" and cover["Version"] == NOT_RECORDED
    assert cover["Output type"] == "Deterministic" and cover["Reference run or Live"] == "Live"
    assert cover["Layer"] == "Internal working draft, not a client deliverable"
    lines = made.state()["lines"]
    assert cover["Fit-gap lines"] == len(lines) == 2
    sheet = _sheets(response.content)["Fit-Gap"]
    assert len(sheet) - 1 == len(lines)
    listed = {
        r["key"]: r
        for r in made.client.get(f"/api/initiatives/{made.id}/deliverables").json()["rows"]
    }
    assert listed["fitgap"]["contents"] == f"{cover['Fit-gap lines']} lines"
    assert "attachment" in response.headers["content-disposition"]
    assert ".xlsx" in response.headers["content-disposition"]


def test_L2_every_unit_row_carries_the_six_unit_columns_filled_from_the_store(
    tmp_path: Path,
) -> None:
    made = _made(tmp_path)
    sheet = _sheets(_download(made, "fitgap", "xlsx").content)["Fit-Gap"]
    header = sheet[0]
    for column in UNIT_COLUMNS:
        assert column in header
    stored = {line["req_id"]: line for line in made.state()["lines"]}
    for row in sheet[1:]:
        values = dict(zip(header, row, strict=True))
        line = stored[values["Requirement ID"]]
        assert values["Source ID"] == line["source_id"] != NOT_RECORDED
        assert values["Basis"] == line["basis"] and values["Provenance"] == line["provenance"]
        assert values["Verification"] == line["verification"]


def test_L2_a_field_with_no_recorded_value_reads_not_recorded_never_an_empty_cell(
    tmp_path: Path,
) -> None:
    made = _made(tmp_path)
    cover = _cover(_download(made, "fitgap", "xlsx").content)
    assert cover["Date"] == NOT_RECORDED and cover["Version"] == NOT_RECORDED
    for name, rows in _sheets(_download(made, "requirements", "xlsx").content).items():
        for row in rows:
            assert all(cell not in (None, "") for cell in row), (name, row)


def test_DLV_09_the_same_download_twice_gives_the_same_bytes(tmp_path: Path) -> None:
    made = _made(tmp_path)
    first = _download(made, "requirements", "xlsx").content
    second = _download(made, "requirements", "xlsx").content
    assert first == second and len(first) > 0


def test_L2_the_reference_initiative_states_reference_run_and_its_handling(rig: DesignRig) -> None:
    response = _download(rig, "sources", "xlsx")
    assert response.status_code == 200, response.text
    cover = _cover(response.content)
    assert cover["Reference run or Live"] == "Reference run"
    assert cover["Handling"].startswith("BASF-confidential")
    sheet = _sheets(response.content)["Sources"]
    assert cover["Sources"] == len(sheet) - 1


def test_L2_csv_is_a_zip_of_a_cover_and_one_file_for_each_dataset_with_a_header_row(
    rig: DesignRig,
) -> None:
    response = _download(rig, "roles", "csv")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = archive.namelist()
        assert names[0].endswith("_cover.csv")
        assert {n.rsplit("_", 1)[-1] for n in names[1:]} >= {
            "Roles.csv",
            "RACI.csv",
            "Rules.csv",
            "Conflicts.csv",
        }
        raci = next(n for n in names if n.endswith("_RACI.csv"))
        rows = list(csv.reader(io.StringIO(archive.read(raci).decode("utf-8-sig"))))
    assert "Permit type" in rows[0] and "Letter" in rows[0]
    assert all(len(row) == len(rows[0]) for row in rows)


# --- L2: what cannot be downloaded -------------------------------------------------------------


def test_L2_a_deliverable_not_created_is_refused_with_the_reason_and_nothing_is_made(
    rig: DesignRig,
) -> None:
    response = _download(rig.fresh(), "target", "xlsx")
    assert response.status_code == 409
    assert "Needs: a chosen target" in response.text and "Nothing was made" in response.text


def test_L2_a_format_the_row_does_not_offer_is_refused(tmp_path: Path) -> None:
    made = _made(tmp_path)
    for key, fmt in (("fitgap", "csv"), ("fitgap", "pdf"), ("target", "xlsx")):
        response = _download(made, key, fmt)
        assert response.status_code == 409, (key, fmt)


def test_L2_an_unknown_deliverable_is_not_found(rig: DesignRig) -> None:
    assert _download(rig, "nothing", "xlsx").status_code == 404


def test_L2_upcoming_deliverables_have_no_download(rig: DesignRig) -> None:
    for key in ("business_case", "roadmap"):
        response = _download(rig, key, "xlsx")
        assert response.status_code == 409 and "No download format in this version" in response.text


# --- Download All ------------------------------------------------------------------------------


def test_L2_download_all_is_one_zip_that_lists_every_deliverable_and_why_any_was_skipped(
    tmp_path: Path,
) -> None:
    made = _made(tmp_path)
    response = made.client.get(f"/api/initiatives/{made.id}/deliverables/download-all")
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert archive.namelist()[0] == "MANIFEST.csv"
        manifest = list(csv.reader(io.StringIO(archive.read("MANIFEST.csv").decode("utf-8-sig"))))
        files = set(archive.namelist()) - {"MANIFEST.csv"}
    assert manifest[0] == ["Deliverable", "File", "Result", "Reason"]
    assert len(manifest) - 1 == 14
    included = {row[1] for row in manifest[1:] if row[2] == "Included"}
    assert included == files and len(included) >= 2
    for row in manifest[1:]:
        if row[2] == "Skipped":
            assert row[1] == "" and row[3] != ""
    reasons = {row[0]: row[3] for row in manifest[1:] if row[2] == "Skipped"}
    assert reasons["Business Case"] == "No download format in this version"
    assert reasons["Capability Map"].startswith("Needs:")


def test_DLV_09_download_all_twice_gives_the_same_bytes(tmp_path: Path) -> None:
    made = _made(tmp_path)
    url = f"/api/initiatives/{made.id}/deliverables/download-all"
    assert made.client.get(url).content == made.client.get(url).content


def test_L2_download_all_with_nothing_ready_says_so_and_makes_nothing(rig: DesignRig) -> None:
    fresh = rig.fresh()
    response = rig.client.get(f"/api/initiatives/{fresh.id}/deliverables/download-all")
    assert response.status_code == 409 and "Nothing was made" in response.text


# --- the writers -------------------------------------------------------------------------------


def _built(*cells: str) -> Built:
    cover = Cover(
        "Init", "Thing", "0.1", "Draft", "Deterministic", "Live", NOT_RECORDED, (), "L", None
    )
    return Built(cover, (Sheet("Data", ("Value",), tuple((cell,) for cell in cells)),))


def test_L2_a_text_that_starts_like_a_formula_is_only_data_in_both_formats() -> None:
    built = _built("=1+1", "+cmd", "-2", "@x", "plain")
    sheet = load_workbook(io.BytesIO(build_xlsx(built)))["Data"]
    for row in range(2, 6):
        cell = sheet.cell(row=row, column=1)
        assert cell.data_type == "s" and cell.quotePrefix is True
    assert sheet.cell(row=6, column=1).quotePrefix is False
    with zipfile.ZipFile(io.BytesIO(build_csv_zip(built, "stem"))) as archive:
        text = archive.read("stem_Data.csv").decode("utf-8-sig")
    assert "'=1+1" in text and "'+cmd" in text and "plain" in text and "'plain" not in text


def test_DLV_09_the_writers_are_deterministic() -> None:
    built = _built("one", "two")
    assert build_xlsx(built) == build_xlsx(built)
    assert build_csv_zip(built, "stem") == build_csv_zip(built, "stem")


# --- names -------------------------------------------------------------------------------------


def test_L2_file_names_are_plain_ascii_without_a_date_and_carry_the_version() -> None:
    assert file_name("SWIFT PTW", "Roles and RACI Matrix", "0.1", "xlsx") == (
        "SWIFT-PTW_Roles-and-RACI-Matrix_v0.1.xlsx"
    )
    assert file_name("Café / ÅB", "Fit-Gap Analysis", "Not recorded", "zip") == (
        "Caf-B_Fit-Gap-Analysis_vnot-recorded.zip"
    )
    assert slug("../../etc") == "etc" and slug("   ") == "initiative"
    assert len(slug("x" * 300)) == 40
    assert version_part("") == "vnot-recorded"
    assert "\\" not in file_name("a\\b", "c", "0.1", "csv")
