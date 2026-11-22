"""Writes the sheets of a deliverable as an Excel workbook or as CSV files (spec 07 5.4; M8).

Pure and deterministic: same sheets, same bytes. The workbook has a Cover sheet first (initiative,
deliverable, version, status, output type, Reference run or Live, date, counts, layer, handling),
then one sheet for each dataset. CSV is a small zip, a cover.csv and one .csv for each dataset, so a
data file keeps its header row as its first row and the file still says what it is (DLV-06).
Formula safety: an Excel text that starts with = + - or @ is an explicit string cell with the quote
prefix style; a CSV text that starts so gets a leading apostrophe, the one safe way a CSV can
carry it.
"""

import csv
import io
import re
from collections.abc import Sequence

from deliverables.datasets import Built, Cell, Cover, Sheet
from export_core.xlsx import (
    bold,
    finish,
    new_workbook,
    set_widths,
    strip_controls,
    write_row,
    zip_parts,
)

COVER_SHEET = "Cover"
MAX_WIDTH = 60
_FORMULA_START = re.compile(r"^[\s]*[=+\-@]")
_SHEET_NAME_UNSAFE = re.compile(r"[\\/*?:\[\]]")


def cover_rows(cover: Cover) -> list[tuple[str, Cell]]:
    rows: list[tuple[str, Cell]] = [
        ("Initiative", cover.initiative),
        ("Deliverable", cover.deliverable),
        ("Version", cover.version),
        ("Status", cover.status),
        ("Output type", cover.output_type),
        ("Reference run or Live", cover.mode),
        ("Date", cover.date),
        *cover.counts,
        ("Layer", cover.layer),
    ]
    if cover.handling is not None:
        rows.append(("Handling", cover.handling))
    return rows


def _sheet_name(name: str, used: set[str]) -> str:
    base = _SHEET_NAME_UNSAFE.sub(" ", name)[:31].strip() or "Sheet"
    candidate, count = base, 1
    while candidate.lower() in used:
        count += 1
        suffix = f" {count}"
        candidate = base[: 31 - len(suffix)] + suffix
    used.add(candidate.lower())
    return candidate


def _widths(sheet: Sheet) -> list[int]:
    widths = [len(column) for column in sheet.columns]
    for row in sheet.rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(str(value)))
    return [min(MAX_WIDTH, width + 2) for width in widths]


def build_xlsx(built: Built) -> bytes:
    workbook = new_workbook()
    cover = workbook.active
    cover.title = COVER_SHEET
    used = {COVER_SHEET.lower()}
    for index, (key, value) in enumerate(cover_rows(built.cover), start=1):
        write_row(cover, index, (key, value))
        bold(cover, index, 1)
    set_widths(cover, (24, 60))
    for sheet in built.sheets:
        target = workbook.create_sheet(_sheet_name(sheet.name, used))
        write_row(target, 1, sheet.columns, header=True)
        for index, row in enumerate(sheet.rows, start=2):
            write_row(target, index, row)
        set_widths(target, _widths(sheet))
        target.freeze_panes = "A2"
    return finish(workbook)


def _csv_cell(value: Cell) -> Cell:
    if not isinstance(value, str):
        return value
    clean = strip_controls(value)
    if _FORMULA_START.match(value) or _FORMULA_START.match(clean):
        return f"'{clean}"
    return clean


def csv_bytes(header: Sequence[str], rows: Sequence[Sequence[Cell]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow([_csv_cell(column) for column in header])
    for row in rows:
        writer.writerow([_csv_cell(value) for value in row])
    return buffer.getvalue().encode("utf-8-sig")


def build_csv_zip(built: Built, stem: str) -> bytes:
    """A cover.csv and one .csv for each sheet, in a zip with a fixed date on every entry."""
    parts: list[tuple[str, bytes]] = [
        (f"{stem}_cover.csv", csv_bytes(("Field", "Value"), cover_rows(built.cover)))
    ]
    used: set[str] = {"cover"}
    for sheet in built.sheets:
        name = _sheet_name(sheet.name, used).replace(" ", "-")
        parts.append((f"{stem}_{name}.csv", csv_bytes(sheet.columns, sheet.rows)))
    return zip_parts(parts)
