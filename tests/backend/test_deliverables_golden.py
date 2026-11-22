"""Golden tests for the deliverables list on the real reference file (spec 07 L1, L2; M8).

The expected counts are the register's own: `Manifest().expected` (backend/loaders/
reference_manifest.py), which is the table of spec 10 section 4 for the v0.8 file: 118 map nodes at
levels 1 to 4, 90 steps, 24 roles, 111 RACI rows, 23 rules, 8 sources, 49 open items. They read
engagements/basf-ptw/, which is BASF-confidential and gitignored, so they run only where the file
is; when it is absent they SKIP and say so, and GOLDEN_REQUIRED=1 turns that into a failure.
Assertion messages hold counts and ids, never file text.
"""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from loaders.reference_loader import ReferenceLoader
from loaders.reference_manifest import INITIATIVE_ID, Manifest
from tests.backend.helpers import loopback_client, make_settings, ticking_clock
from tests.backend.test_reference_golden import DEMO_DIR, _require_the_real_file

pytestmark = pytest.mark.golden


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> TestClient:
    _require_the_real_file()
    root = tmp_path_factory.mktemp("deliverables-golden")
    data_dir = root / "data"
    ReferenceLoader(data_dir, DEMO_DIR, clock=ticking_clock()).ensure()
    settings = make_settings(data_dir=data_dir, demo_data_dir=root / "no-demo")
    return loopback_client(create_app(settings, load_reference=False))


def _rows(client: TestClient) -> dict[str, dict[str, Any]]:
    response = client.get(f"/api/initiatives/{INITIATIVE_ID}/deliverables")
    assert response.status_code == 200, response.text
    return {row["key"]: row for row in response.json()["rows"]}


def test_L1_the_listed_counts_equal_the_register_counts_of_the_real_file(
    client: TestClient,
) -> None:
    expected = Manifest().expected
    rows = _rows(client)
    levels = ", ".join(
        f"Level {n}: {expected[f'capability_nodes_level_{n}']}" for n in (1, 2, 3, 4)
    )
    assert rows["map"]["contents"] == levels
    assert rows["hierarchy"]["contents"] == f"{expected['capability_nodes_l1_to_l4']} items"
    assert rows["sources"]["contents"] == f"{expected['sources']} documents, pages not recorded"
    assert rows["steps"]["contents"] == f"{expected['process_steps']} steps"
    assert rows["roles"]["contents"] == f"{expected['raci_rows']} rows, {expected['roles']} roles"
    assert rows["questions"]["contents"] == f"{expected['clarifications']} questions"


def test_L1_the_overview_counts_equal_the_list_and_home(client: TestClient) -> None:
    expected = Manifest().expected
    overview = client.get(f"/api/initiatives/{INITIATIVE_ID}/overview").json()
    counts = {line["label"]: line["value"] for line in overview["counts"]}
    assert counts["As-Is Sources"] == f"{expected['sources']} sources"
    assert counts["Process Steps"] == f"{expected['process_steps']} steps"
    assert counts["Open Items"] is not None
    listing = client.get("/api/initiatives").json()
    home = next(e for e in listing["initiatives"] if e["id"] == INITIATIVE_ID)
    ready = sum(1 for row in _rows(client).values() if row["ready"])
    assert home["deliverables"] == ready
    assert home["next"] == overview["next_action"]["title"]


# --- the files (L2): counts in a file equal the register counts of the real file -----------------


def _cover_and_sheets(client: TestClient, key: str) -> tuple[dict[str, Any], dict[str, list[Any]]]:
    import io

    from openpyxl import load_workbook  # type: ignore[import-untyped]

    response = client.get(
        f"/api/initiatives/{INITIATIVE_ID}/deliverables/{key}/download", params={"format": "xlsx"}
    )
    assert response.status_code == 200, response.text
    workbook = load_workbook(io.BytesIO(response.content))
    sheets = {
        sheet.title: [list(row) for row in sheet.iter_rows(values_only=True)]
        for sheet in workbook.worksheets
    }
    cover = {row[0]: row[1] for row in sheets["Cover"] if row[0] is not None}
    return cover, sheets


def test_L2_the_roles_workbook_holds_the_register_counts(client: TestClient) -> None:
    expected = Manifest().expected
    cover, sheets = _cover_and_sheets(client, "roles")
    assert cover["RACI rows"] == expected["raci_rows"]
    assert cover["Roles"] == expected["roles"] and cover["Rules"] == expected["rules"]
    assert cover["Reference run or Live"] == "Reference run"
    assert len(sheets["Roles"]) - 1 == expected["roles"]
    assert len(sheets["Rules"]) - 1 == expected["rules"]
    assert len({row[0] for row in sheets["RACI"][1:]}) == expected["raci_rows"]
    assert "Permit type" in sheets["RACI"][0]


def test_L2_the_steps_and_questions_workbooks_hold_the_register_counts(client: TestClient) -> None:
    expected = Manifest().expected
    steps_cover, steps = _cover_and_sheets(client, "steps")
    assert steps_cover["Steps"] == expected["process_steps"]
    assert len(steps["Steps"]) - 1 == expected["process_steps"]
    questions_cover, questions = _cover_and_sheets(client, "questions")
    assert questions_cover["Questions"] == expected["clarifications"]
    assert len(questions["Workshop Questions"]) - 1 == expected["clarifications"]
    for header in ("Source ID", "Location", "Basis", "Confidence", "Provenance", "Verification"):
        assert header in steps["Steps"][0] and header in questions["Workshop Questions"][0]


def test_L2_a_real_file_has_no_empty_cell_and_the_unit_columns_are_filled_from_the_store(
    client: TestClient,
) -> None:
    _, sheets = _cover_and_sheets(client, "steps")
    header, *rows = sheets["Steps"]
    assert all(cell not in (None, "") for row in rows for cell in row)
    source = header.index("Source ID")
    assert all(row[source] != "Not recorded" for row in rows)


def test_L2_the_questions_document_holds_the_register_count(client: TestClient) -> None:
    import io

    from docx import Document

    expected = Manifest().expected
    response = client.get(
        f"/api/initiatives/{INITIATIVE_ID}/deliverables/questions/download",
        params={"format": "docx"},
    )
    assert response.status_code == 200, response.text
    tables = Document(io.BytesIO(response.content)).tables
    cover = {row.cells[0].text: row.cells[1].text for row in tables[0].rows}
    assert cover["Questions"] == str(expected["clarifications"])
    assert len(tables[1].rows) - 1 == expected["clarifications"]
