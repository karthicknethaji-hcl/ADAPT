"""Tests for the Word downloads (spec 07 DLV-05 to DLV-09; story L2; M8c): Workshop Questions,
Requirements and the Target Solution Profile. A file is read back with python-docx and checked
against the same counts the API gives for the same screen. Nothing here calls a model."""

import io
from pathlib import Path
from typing import Any

import pytest
from docx import Document

from deliverables.datasets import UNIT_COLUMNS, Built, Cover, Sheet
from deliverables.docx_out import build_docx
from tests.backend.design_support import DesignRig
from tests.backend.test_deliverables import _made

NOT_RECORDED = "Not recorded"


@pytest.fixture
def rig(tmp_path: Path) -> DesignRig:
    return DesignRig(tmp_path)


def _download(rig: DesignRig, key: str, initiative_id: str | None = None) -> Any:
    return rig.client.get(
        f"/api/initiatives/{initiative_id or rig.id}/deliverables/{key}/download",
        params={"format": "docx"},
    )


def _tables(content: bytes) -> list[list[list[str]]]:
    document = Document(io.BytesIO(content))
    return [[[cell.text for cell in row.cells] for row in table.rows] for table in document.tables]


def test_L2_a_requirements_document_states_what_it_is_and_its_counts_equal_the_screen(
    tmp_path: Path,
) -> None:
    made = _made(tmp_path)
    response = _download(made, "requirements")
    assert response.status_code == 200, response.text
    assert ".docx" in response.headers["content-disposition"]
    tables = _tables(response.content)
    cover = {row[0]: row[1] for row in tables[0]}
    assert cover["Initiative"] == "Synthetic loans" and cover["Deliverable"] == "Requirements"
    assert cover["Reference run or Live"] == "Live" and cover["Version"] == NOT_RECORDED
    lines = made.state()["lines"]
    assert cover["Requirements"] == str(len(lines))
    header, *rows = tables[1]
    assert len(rows) == len(lines)
    for column in UNIT_COLUMNS:
        assert column in header
    assert all(cell != "" for row in rows for cell in row)


def test_L2_a_target_profile_document_has_every_field_of_the_profile(tmp_path: Path) -> None:
    made = _made(tmp_path)
    response = _download(made, "target")
    assert response.status_code == 200, response.text
    profile = {row[0]: row[1] for row in _tables(response.content)[1][1:]}
    assert profile["Vendor"] == "Example Vendor" and profile["Product"] == "Example Product"
    assert profile["Edition"] == NOT_RECORDED and profile["Version"] == NOT_RECORDED


def test_L2_workshop_questions_come_as_a_document_from_the_reference_initiative(
    rig: DesignRig,
) -> None:
    response = _download(rig, "questions")
    assert response.status_code == 200, response.text
    tables = _tables(response.content)
    cover = {row[0]: row[1] for row in tables[0]}
    assert cover["Reference run or Live"] == "Reference run"
    assert cover["Questions"] == str(len(tables[1]) - 1)
    assert "Question" in tables[1][0]


def test_DLV_09_the_same_document_twice_gives_the_same_bytes(tmp_path: Path) -> None:
    made = _made(tmp_path)
    assert _download(made, "requirements").content == _download(made, "requirements").content


def test_L2_document_properties_are_fixed_and_name_no_person() -> None:
    cover = Cover(
        "Init", "Thing", "0.1", "Draft", "Deterministic", "Live", NOT_RECORDED, (), "L", None
    )
    built = Built(cover, (Sheet("Data", ("Value",), (("one",), ("=two",))),))
    properties = Document(io.BytesIO(build_docx(built))).core_properties
    assert (
        properties.author == "Blueprint Studio"
        and properties.last_modified_by == "Blueprint Studio"
    )
    assert (properties.created.year, properties.created.month, properties.created.day) == (
        2026,
        1,
        1,
    )
    assert build_docx(built) == build_docx(built)


def test_L2_an_empty_table_says_so_in_words_instead_of_an_empty_table() -> None:
    cover = Cover(
        "Init", "Thing", "0.1", "Draft", "Deterministic", "Live", NOT_RECORDED, (), "L", None
    )
    built = Built(cover, (Sheet("Data", ("Value",), ()),))
    text = "\n".join(p.text for p in Document(io.BytesIO(build_docx(built))).paragraphs)
    assert "Not recorded: this table has no rows." in text
