"""Writes a deliverable as a Word document (spec 07 5.4; M8c): the same Built the workbook is made
from, so the document says what the workbook says and its counts are the same counts.

The document opens with a cover table (initiative, deliverable, version, status, output type,
Reference run or Live, date, counts, layer, handling) and then holds each dataset as a table with a
header row, on landscape pages in a small type, because a unit-bearing table carries the six unit
columns. Deterministic: the core properties are fixed and the zip is rewritten with a fixed date on
every entry, so the same data gives the same bytes (DLV-09). python-docx is the library (MIT);
it brings lxml (BSD-3-Clause) and typing_extensions (PSF-2.0)."""

import io
from datetime import datetime
from typing import Any, Final

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Cm, Pt

from deliverables.datasets import Built, Sheet
from deliverables.files import cover_rows
from export_core.xlsx import fixed_zip, strip_controls

_CREATOR: Final = "Blueprint Studio"
_FIXED_TIME: Final = datetime(2026, 1, 1, 0, 0, 0)
_TABLE_STYLE: Final = "Table Grid"
_TABLE_FONT_PT: Final = 8


def _clean(value: object) -> str:
    return strip_controls(str(value))


def _shrink(table: Any) -> None:
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.size = Pt(_TABLE_FONT_PT)


def _sheet_table(document: Any, sheet: Sheet) -> None:
    document.add_heading(_clean(sheet.name), level=1)
    if not sheet.rows:
        document.add_paragraph("Not recorded: this table has no rows.")
        return
    table = document.add_table(rows=1, cols=len(sheet.columns))
    table.style = _TABLE_STYLE
    for index, column in enumerate(sheet.columns):
        cell = table.rows[0].cells[index]
        cell.text = ""
        cell.paragraphs[0].add_run(_clean(column)).bold = True
    for row in sheet.rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            cells[index].text = _clean(value)
    _shrink(table)


def build_docx(built: Built) -> bytes:
    document = Document()
    section = document.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width, section.page_height = section.page_height, section.page_width
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Cm(1.5))
    document.add_heading(_clean(built.cover.deliverable), level=0)
    cover = document.add_table(rows=0, cols=2)
    cover.style = _TABLE_STYLE
    for key, value in cover_rows(built.cover):
        cells = cover.add_row().cells
        cells[0].text = ""
        cells[0].paragraphs[0].add_run(_clean(key)).bold = True
        cells[1].text = _clean(value)
    _shrink(cover)
    for sheet in built.sheets:
        _sheet_table(document, sheet)
    properties = document.core_properties
    properties.author = _CREATOR
    properties.last_modified_by = _CREATOR
    properties.created = _FIXED_TIME
    properties.modified = _FIXED_TIME
    properties.title = _clean(f"{built.cover.initiative}: {built.cover.deliverable}")
    properties.comments = built.cover.layer
    properties.revision = 1
    buffer = io.BytesIO()
    document.save(buffer)
    return fixed_zip(buffer.getvalue())
