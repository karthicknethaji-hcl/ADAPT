"""Characterisation of the Frame workbook (M8): the exact bytes `frame/workbook.py` writes today.

Committed on its own, before the shared helpers move to `export_core` (M8 decision D-11), so the
move is proved to change nothing: the capability map's .xlsx and the import template are the same
bytes after it as before. The inputs are synthetic. If a change to the workbook is wanted, it is a
change request and the hashes here change with it, never to make a refactor pass."""

import hashlib

from frame.workbook import ExportAbout, ExportNode, build_export, build_template

NODES = [
    ExportNode(
        "A1",
        1,
        "Synthetic group",
        None,
        "Why one",
        "proposed",
        "generated",
        "Inferred",
        "Automated",
    ),
    ExportNode(
        "B1", 2, "Synthetic capability", "A1", None, "confirmed", "generated", "Stated", "Edited"
    ),
    ExportNode(
        "C1",
        3,
        "=Synthetic sub-capability",
        "B1",
        "A formula-like name",
        "supplied",
        "supplied",
        "Stated",
        "Manual",
    ),
    ExportNode("D1", 4, "Synthetic item", "C1", None, "edited", "added", "Inferred", "Manual"),
]
BASELINE = ExportAbout(
    "Synthetic initiative", "Capability Map", "0.1", "Baseline", "Live", False, "2026-11-22"
)
DRAFT = ExportAbout(
    "Synthetic initiative",
    "Capability Map",
    "0.2",
    "Draft",
    "Reference run",
    True,
    "2026-11-22",
    baseline_version="0.1",
)

EXPORT_SHA256 = "d39fe94a8aa03f7377a3fbb610be3adf977406a5a984b48f3bf16a039d662642"
DRAFT_EXPORT_SHA256 = "d380b5673282c7123e326a5985f0b4694fddb240542e1a68ffdd61626243e4a5"
TEMPLATE_SHA256 = "9fa6f0d0f5abf07065155c88dee49ed962e239aac180aec94d1f178ce2c0951c"


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_L2_the_map_workbook_bytes_are_those_recorded_before_the_helpers_moved() -> None:
    assert _hash(build_export(NODES, BASELINE)) == EXPORT_SHA256
    assert _hash(build_export(NODES, DRAFT)) == DRAFT_EXPORT_SHA256


def test_L2_the_import_template_bytes_are_those_recorded_before_the_helpers_moved() -> None:
    assert _hash(build_template()) == TEMPLATE_SHA256


def test_DLV_09_building_the_map_workbook_twice_gives_the_same_bytes() -> None:
    assert build_export(NODES, BASELINE) == build_export(NODES, BASELINE)
