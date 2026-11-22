"""The parts every Excel workbook the product writes shares: a workbook with fixed properties, text
cells that no program can run, and bytes that depend only on the content.

Moved here from `frame/workbook.py` (M8), where they served the capability map alone; the map's own
bytes are unchanged and a test holds them to that. Pure: no file access, no network, no clock.

Export safety (formula injection). Every text is stored as an explicit string cell. A text that
starts with = + - or @, after optional leading spaces, also gets the cell style "quote prefix", so
no spreadsheet program evaluates it and the text stays exactly as it was. A person who saves the
sheet as CSV leaves this protection behind, because CSV has no cell styles.

Determinism. openpyxl's own save stamps the current time on the file and on every entry. Its writer
class does not, so the workbook is written through that, and the entries are rewritten in a fixed
order with a fixed date.
"""

import io
import re
import unicodedata
import zipfile
from collections.abc import Sequence
from datetime import datetime
from typing import Any, Final

from openpyxl import Workbook  # type: ignore[import-untyped]
from openpyxl.styles import Font  # type: ignore[import-untyped]
from openpyxl.utils import get_column_letter  # type: ignore[import-untyped]
from openpyxl.writer.excel import ExcelWriter  # type: ignore[import-untyped]

NOT_RECORDED: Final = "Not recorded"

_WHITESPACE_CONTROLS = "\t\n\r\x0b\x0c"
# Not allowed in XML (Word and Excel files) and not text: dropped with the control characters.
_NONCHARACTERS = "\ufffe\uffff"
_FORMULA_START = re.compile(r"^\s*[=+\-@]")
_CREATOR = "Blueprint Studio"
_FIXED_TIME = datetime(2026, 1, 1, 0, 0, 0)
_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
_ZIP_COMPRESSION_LEVEL = 6


def strip_controls(text: str) -> str:
    """Tabs and line breaks become a space; every other control character is dropped."""
    return "".join(
        " " if character in _WHITESPACE_CONTROLS else character
        for character in text
        if character in _WHITESPACE_CONTROLS
        or (unicodedata.category(character) not in ("Cc", "Cs") and character not in _NONCHARACTERS)
    )


def recorded(text: str | None) -> str:
    """A blank value is "Not recorded", never an empty cell or an invented value (rule 1)."""
    return text if text is not None and text.strip() else NOT_RECORDED


def new_workbook() -> Any:
    workbook = Workbook()
    workbook.properties.creator = _CREATOR
    workbook.properties.lastModifiedBy = _CREATOR
    workbook.properties.created = _FIXED_TIME
    workbook.properties.modified = _FIXED_TIME
    return workbook


def put_text(sheet: Any, row: int, column: int, text: str) -> None:
    """Write a text so that no program can run it: always a string cell, quote-prefixed if risky."""
    clean = strip_controls(text)
    if not clean:
        return
    cell = sheet.cell(row=row, column=column)
    cell.value = clean
    cell.data_type = "s"
    if _FORMULA_START.match(clean):
        cell.quotePrefix = True


def write_row(
    sheet: Any, row: int, values: Sequence[str | int | None], header: bool = False
) -> None:
    for column, value in enumerate(values, start=1):
        if value is None:
            continue
        if isinstance(value, int):
            sheet.cell(row=row, column=column, value=value)
        else:
            put_text(sheet, row, column, value)
        if header:
            sheet.cell(row=row, column=column).font = Font(bold=True)


def bold(sheet: Any, row: int, column: int) -> None:
    sheet.cell(row=row, column=column).font = Font(bold=True)


def set_widths(sheet: Any, widths: Sequence[int]) -> None:
    for column, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width


def finish(workbook: Any) -> bytes:
    """Serialise, then rewrite the zip so the bytes depend only on the content."""
    buffer = io.BytesIO()
    archive = zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED)
    ExcelWriter(workbook, archive).save()
    return fixed_zip(buffer.getvalue())


def fixed_zip(raw: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(raw)) as source:
        names = sorted(source.namelist(), key=lambda name: (name != "[Content_Types].xml", name))
        parts = [(name, source.read(name)) for name in names]
    return zip_parts(parts)


def zip_parts(parts: Sequence[tuple[str, bytes]]) -> bytes:
    """A zip of the named parts in the order given, with a fixed date on every entry."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
        for name, content in parts:
            info = zipfile.ZipInfo(name, date_time=_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            target.writestr(info, content, compresslevel=_ZIP_COMPRESSION_LEVEL)
    return buffer.getvalue()
