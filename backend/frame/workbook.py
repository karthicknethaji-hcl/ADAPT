"""The Excel workbook of a capability map: read an import, write the template and the export.

Spec 04 sections 3 (FRM-06 to FRM-08, FRM-21) and 5.3; M4 plan sections 3.4 and 3.6.

Pure: bytes in, values out. No file access, no network, no clock. Deterministic: the same inputs
give the same bytes.

The layout is flat, one row per node (spec 04 5.3):
  Model   ID, Level, Name, Parent ID. The export adds Why, Status, Origin, Basis and Provenance.
  Totals  Level, Declared count, one row for each of the four levels.
  About   export only: a key and value list. The importer never reads it.
The importer reads exactly Model and Totals. Header matching ignores case and extra spaces. Every
other sheet and column is listed in ImportResult.not_imported; nothing is ignored silently.

The file is untrusted data (CLAUDE.md rule 5). The importer refuses a file over MAX_IMPORT_BYTES,
anything that is not a plain .xlsx (macro-enabled and older formats included), and a file that
unpacks to more than MAX_UNPACKED_BYTES. It reads with openpyxl in read-only mode and with cached
values only, so no formula is ever evaluated, and it does not load external links. Control
characters are removed from every text it keeps. A text that starts with = + - or @ is only data:
it is stored, never run. A file that cannot be read gives a problem, never an exception.

Export safety (formula injection). Every text the export writes is stored as an explicit string
cell. A text that starts with = + - or @, after optional leading spaces, also gets the cell style
"quote prefix". So no spreadsheet program evaluates it, and the text stays exactly as it was, with
no characters added: the importer needs no rule to take anything back out, and the export then
import round trip returns identical names. The quote prefix is what Excel itself sets when a
person types an apostrophe first. Limit: a person who saves the sheet as CSV leaves this
protection behind, because CSV has no cell styles.

The cap on rows counts sheet rows. Rows the importer must not read are reported, never dropped:
content after row MAX_IMPORT_ROWS + 1 is a problem even when blank rows come before it.
"""

import io
import logging
import re
import unicodedata
import zipfile
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from openpyxl import Workbook, load_workbook  # type: ignore[import-untyped]
from openpyxl.styles import Font  # type: ignore[import-untyped]
from openpyxl.utils import get_column_letter  # type: ignore[import-untyped]
from openpyxl.writer.excel import ExcelWriter  # type: ignore[import-untyped]

logger = logging.getLogger(__name__)

MAX_IMPORT_BYTES = 5 * 1024 * 1024
MAX_IMPORT_ROWS = 5000
# Cells read from one sheet. A stray cell far to the right widens every row, and reading must
# stay bounded in time whatever the file holds.
MAX_IMPORT_CELLS = 200_000
# What the file may unpack to. A zip bomb is small on the wire and huge once opened.
MAX_UNPACKED_BYTES = 50 * 1024 * 1024
MAX_NAME_LENGTH = 120
MAX_ID_LENGTH = 40
# A long list of problems helps no one: the first ones are named, the rest are counted.
MAX_LISTED = 50

LEVELS = (1, 2, 3, 4)
SHEET_MODEL = "Model"
SHEET_TOTALS = "Totals"
SHEET_ABOUT = "About"
MODEL_COLUMNS = ("ID", "Level", "Name", "Parent ID")
EXPORT_ONLY_COLUMNS = ("Why", "Status", "Origin", "Basis", "Provenance")
TOTALS_COLUMNS = ("Level", "Declared count")
NOT_RECORDED = "Not recorded"
CONFIDENTIAL_MARKING = "BASF-confidential working data; not hosted"

NOT_XLSX = "This is not an .xlsx workbook."
UNREADABLE = "The file could not be read as an Excel workbook."

# Sheet rows in Excel itself: a valid file cannot go past this, so a scan always ends here.
_EXCEL_ROW_CEILING = 1_048_576
_WHITESPACE_CONTROLS = "\t\n\r\x0b\x0c"
_LABEL_LENGTH = 60
_MAIN_CONTENT_TYPE = b"spreadsheetml.sheet.main+xml"
_FORMULA_START = re.compile(r"^\s*[=+\-@]")
_WHOLE_NUMBER = re.compile(r"[0-9]{1,15}")
# An id travels in the address of an edit, move or remove. These characters cannot, so a file that
# uses one is refused with the reason instead of being kept and then failing every edit.
_ID_UNSAFE = re.compile(r"[/\\?#%]")

_CREATOR = "Blueprint Studio"
_FIXED_TIME = datetime(2026, 1, 1, 0, 0, 0)
_ZIP_TIME = (1980, 1, 1, 0, 0, 0)
_ZIP_COMPRESSION_LEVEL = 6

_TEMPLATE_ROWS: tuple[tuple[str, int, str, str | None], ...] = (
    ("1", 1, "Example top level", None),
    ("1.1", 2, "Example group", "1"),
    ("1.1.1", 3, "Example capability", "1.1"),
    ("1.1.1.1", 4, "Example sub-capability", "1.1.1"),
    ("1.1.1.2", 4, "Second example sub-capability", "1.1.1"),
)


# --- The import -----------------------------------------------------------------------------


@dataclass(frozen=True)
class ImportedNode:
    """One node as the file states it. `row` is the sheet row, so its source is "Model!row"."""

    id: str
    level: int
    name: str
    parent_id: str | None
    row: int


@dataclass(frozen=True)
class ImportResult:
    """What the file holds. The caller keeps nothing unless `ok`.

    nodes         every node, in file order; empty when there is any problem
    counts        nodes per level 1 to 4, as found in the sheet
    declared      the counts the Totals sheet declares (only the levels it declares validly)
    not_imported  extra sheets and columns, each described in words
    problems      what is wrong, in plain words; ids and levels may be named, other cell text not
    warnings      things worth saying that do not stop the import (siblings sharing a name)
    """

    nodes: tuple[ImportedNode, ...]
    counts: dict[int, int]
    declared: dict[int, int]
    not_imported: tuple[str, ...]
    problems: tuple[str, ...]
    warnings: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return not self.problems


@dataclass(frozen=True)
class _Scan:
    """The rows of one sheet that hold something: (sheet row number, cell values)."""

    rows: tuple[tuple[int, tuple[Any, ...]], ...]
    # What stopped the reading, in words; None when the whole sheet was read.
    limit: str | None


@dataclass(frozen=True)
class _Header:
    columns: dict[str, int]
    problems: tuple[str, ...]
    extras: tuple[str, ...]
    named: frozenset[int]


@dataclass(frozen=True)
class _Record:
    """One Model row after its own fields were checked. None means the field was unusable."""

    row: int
    id: str | None
    level: int | None
    name: str | None
    parent: str | None
    parent_unusable: bool


@dataclass(frozen=True)
class _ModelRead:
    counts: dict[int, int]
    nodes: tuple[ImportedNode, ...]
    problems: tuple[str, ...]
    warnings: tuple[str, ...]
    not_imported: tuple[str, ...]
    complete: bool


@dataclass(frozen=True)
class _TotalsRead:
    declared: dict[int, int]
    problems: tuple[str, ...]
    not_imported: tuple[str, ...]


def read_model(data: bytes) -> ImportResult:
    """Read an import workbook. Never raises: a file that cannot be used gives problems."""
    refusal = _container_problem(data)
    if refusal is not None:
        return _refused(refusal)
    try:
        return _read_workbook(data)
    except Exception as error:
        # A boundary for untrusted input: openpyxl and the XML parser raise many kinds of error
        # on a damaged file. All of them mean the same thing here. The error text may quote the
        # file, so only its type is logged.
        logger.warning("Workbook could not be read (%s).", type(error).__name__)
        return _refused(UNREADABLE)


def _refused(problem: str) -> ImportResult:
    return ImportResult(
        nodes=(),
        counts=dict.fromkeys(LEVELS, 0),
        declared={},
        not_imported=(),
        problems=(problem,),
    )


def _container_problem(data: bytes) -> str | None:
    """Refuse what is too big, not an .xlsx, macro-enabled or a zip bomb, before parsing."""
    if len(data) > MAX_IMPORT_BYTES:
        return f"The file is larger than {MAX_IMPORT_BYTES // (1024 * 1024)} MB."
    if not data.startswith(b"PK\x03\x04"):
        return NOT_XLSX
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            if sum(entry.file_size for entry in entries) > MAX_UNPACKED_BYTES:
                return "The file is too large once it is unpacked."
            names = {entry.filename for entry in entries}
            if "xl/workbook.xml" not in names or "[Content_Types].xml" not in names:
                return NOT_XLSX
            if any(name.lower().endswith("vbaproject.bin") for name in names):
                return NOT_XLSX
            if _MAIN_CONTENT_TYPE not in archive.read("[Content_Types].xml"):
                return NOT_XLSX
    except zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, OSError, ValueError:
        return UNREADABLE
    return None


def _read_workbook(data: bytes) -> ImportResult:
    workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
    try:
        names: list[str] = [str(name) for name in workbook.sheetnames]
        model_name = _find_sheet(names, SHEET_MODEL)
        totals_name = _find_sheet(names, SHEET_TOTALS)
        problems: list[str] = []
        not_imported = [
            f'sheet "{_label(name)}"' for name in names if name not in (model_name, totals_name)
        ]
        counts = dict.fromkeys(LEVELS, 0)
        nodes: tuple[ImportedNode, ...] = ()
        warnings: tuple[str, ...] = ()
        model_complete = False

        if model_name is None:
            problems.append(f"The workbook has no sheet named {SHEET_MODEL}.")
        else:
            model = _read_model_sheet(workbook[model_name])
            counts, nodes, warnings = model.counts, model.nodes, model.warnings
            model_complete = model.complete
            problems.extend(model.problems)
            not_imported.extend(model.not_imported)

        declared: dict[int, int] = {}
        if totals_name is None:
            problems.append(f"The workbook has no sheet named {SHEET_TOTALS}.")
        else:
            totals = _read_totals_sheet(workbook[totals_name])
            declared = totals.declared
            problems.extend(totals.problems)
            not_imported.extend(totals.not_imported)
            if model_complete and not totals.problems:
                problems.extend(_mismatches(counts, declared))
    finally:
        workbook.close()

    listed_problems = _listed(problems, "problems")
    return ImportResult(
        nodes=nodes if not problems else (),
        counts=counts,
        declared=declared,
        not_imported=tuple(not_imported),
        problems=listed_problems,
        warnings=_listed(list(warnings), "warnings"),
    )


def _mismatches(counts: dict[int, int], declared: dict[int, int]) -> list[str]:
    found: list[str] = []
    for level in LEVELS:
        said = declared.get(level)
        if said is not None and said != counts[level]:
            noun = "item" if said == 1 else "items"
            found.append(f"The file says {said} level {level} {noun} and holds {counts[level]}.")
    return found


def _listed(items: list[str], noun: str) -> tuple[str, ...]:
    if len(items) <= MAX_LISTED:
        return tuple(items)
    hidden = len(items) - MAX_LISTED
    return (*items[:MAX_LISTED], f"{hidden} more {noun} were not listed.")


# --- Reading the Model sheet ----------------------------------------------------------------


def _read_model_sheet(sheet: Any) -> _ModelRead:
    scan = _scan_sheet(sheet, SHEET_MODEL)
    header = _read_header(SHEET_MODEL, _header_values(scan), MODEL_COLUMNS)
    counts = dict.fromkeys(LEVELS, 0)
    problems = list(header.problems)
    not_imported = list(header.extras)
    if header.problems:
        return _ModelRead(counts, (), tuple(problems), (), tuple(not_imported), complete=False)

    body = [(number, values) for number, values in scan.rows if number != 1]
    row_problems: list[tuple[int, str]] = []
    records: list[_Record] = []
    for number, values in body:
        record = _read_record(number, values, header.columns, row_problems)
        if record is None:
            continue
        records.append(record)
        if record.level is not None:
            counts[record.level] += 1

    not_imported.extend(_unnamed_with_data(SHEET_MODEL, body, header.named))
    first_use = _check_structure(records, row_problems)
    problems.extend(text for _, text in sorted(row_problems, key=lambda item: item[0]))
    if scan.limit is not None:
        problems.append(scan.limit)
    elif counts[1] != 1:
        problems.append("There must be exactly one level 1 item.")

    nodes = tuple(
        ImportedNode(record.id, record.level, record.name, record.parent, record.row)
        for record in records
        if record.id is not None and record.level is not None and record.name is not None
    )
    return _ModelRead(
        counts=counts,
        nodes=nodes,
        problems=tuple(problems),
        warnings=tuple(_sibling_warnings(records, first_use)),
        not_imported=tuple(not_imported),
        complete=scan.limit is None,
    )


def _header_values(scan: _Scan) -> tuple[Any, ...]:
    """The first sheet row is the header row. If it is blank there is no header."""
    if scan.rows and scan.rows[0][0] == 1:
        return scan.rows[0][1]
    return ()


def _read_record(
    number: int,
    values: tuple[Any, ...],
    columns: dict[str, int],
    problems: list[tuple[int, str]],
) -> _Record | None:
    def cell(column: str) -> Any:
        position = columns[column]
        return values[position] if position < len(values) else None

    raw_id, raw_level, raw_name, raw_parent = (cell(column) for column in MODEL_COLUMNS)
    if all(_is_blank(raw) for raw in (raw_id, raw_level, raw_name, raw_parent)):
        return None

    def problem(text: str) -> None:
        problems.append((number, f"Row {number}: {text}"))

    item_id = _id_text(raw_id, "ID", problem)
    level = _whole_number(raw_level)
    if level not in LEVELS:
        problem("level must be 1, 2, 3 or 4.")
        level = None
    name = _name_text(raw_name, problem)
    parent_text = _plain_text(raw_parent)
    parent: str | None = None
    parent_unusable = False
    if parent_text is None:
        problem("the Parent ID is not plain text. Format the Parent ID column as text.")
        parent_unusable = True
    elif len(parent_text) > MAX_ID_LENGTH:
        problem(f"the Parent ID is longer than {MAX_ID_LENGTH} characters.")
        parent_unusable = True
    elif parent_text:
        parent = parent_text
    return _Record(number, item_id, level, name, parent, parent_unusable)


def _id_text(raw: Any, label: str, problem: Callable[[str], None]) -> str | None:
    text = _plain_text(raw)
    if text is None:
        problem(f"the {label} is not plain text. Format the {label} column as text.")
        return None
    if not text:
        problem(f"the {label} is empty.")
        return None
    if len(text) > MAX_ID_LENGTH:
        problem(f"the {label} is longer than {MAX_ID_LENGTH} characters.")
        return None
    if text in (".", "..") or _ID_UNSAFE.search(text):
        problem(f"the {label} cannot be . or .. or contain a slash, a backslash, ?, # or %.")
        return None
    return text


def _name_text(raw: Any, problem: Callable[[str], None]) -> str | None:
    text = _plain_text(raw)
    if text is None:
        problem("the name is not text.")
        return None
    if not text:
        problem("the name is empty.")
        return None
    if len(text) > MAX_NAME_LENGTH:
        problem(f"the name is longer than {MAX_NAME_LENGTH} characters.")
        return None
    return text


def _check_structure(records: list[_Record], problems: list[tuple[int, str]]) -> dict[str, _Record]:
    """Unique ids, and every parent exactly one level above. Returns the first row of each id."""
    first_use: dict[str, _Record] = {}
    for record in records:
        if record.id is None or record.level is None:
            continue
        earlier = first_use.get(record.id)
        if earlier is None:
            first_use[record.id] = record
        else:
            problems.append(
                (
                    record.row,
                    f"Row {record.row}: the ID {record.id} is already used on row {earlier.row}.",
                )
            )
    for record in records:
        if record.id is None or record.level is None or first_use.get(record.id) is not record:
            continue
        if record.parent_unusable:
            continue
        message = _parent_problem(record, record.level, first_use)
        if message is not None:
            problems.append((record.row, f"Row {record.row}: {message}"))
    return first_use


def _parent_problem(record: _Record, level: int, first_use: dict[str, _Record]) -> str | None:
    if level == 1:
        return "a level 1 item cannot have a parent." if record.parent else None
    if record.parent is None:
        return f"a level {level} item needs a parent."
    parent = first_use.get(record.parent)
    if parent is None:
        return f"the parent {record.parent} does not exist."
    if parent.level != level - 1:
        return f"the parent {record.parent} is not on level {level - 1}."
    return None


def _sibling_warnings(records: list[_Record], first_use: dict[str, _Record]) -> list[str]:
    """Siblings that share a name. Said, never refused: an import is as written (FRM-08)."""
    groups: dict[tuple[str, str], list[_Record]] = {}
    for record in records:
        if (
            record.id is None
            or record.level is None
            or record.name is None
            or record.parent is None
            or first_use.get(record.id) is not record
        ):
            continue
        parent = first_use.get(record.parent)
        if parent is None or parent.level != record.level - 1:
            continue
        groups.setdefault((record.parent, _key(record.name)), []).append(record)
    warnings: list[str] = []
    for (parent_id, _), group in groups.items():
        if len(group) < 2:
            continue
        ids = [member.id for member in group if member.id is not None]
        count = "Two" if len(group) == 2 else str(len(group))
        warnings.append(
            f"{count} items in level {group[0].level} under {parent_id} share a name: "
            f"ids {_join(ids)}."
        )
    return warnings


def _join(items: list[str]) -> str:
    if len(items) <= 2:
        return " and ".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def _unnamed_with_data(
    sheet: str, body: list[tuple[int, tuple[Any, ...]]], named: frozenset[int]
) -> list[str]:
    """Columns with no heading that still hold data: said, since they are not imported."""
    holding: set[int] = set()
    for _, values in body:
        for position, value in enumerate(values):
            if position not in named and position not in holding and not _is_blank(value):
                holding.add(position)
    return [
        f'the unnamed column {get_column_letter(position + 1)} of sheet "{sheet}"'
        for position in sorted(holding)
    ]


# --- Reading the Totals sheet ---------------------------------------------------------------


def _read_totals_sheet(sheet: Any) -> _TotalsRead:
    scan = _scan_sheet(sheet, SHEET_TOTALS)
    header = _read_header(SHEET_TOTALS, _header_values(scan), TOTALS_COLUMNS)
    not_imported = list(header.extras)
    if header.problems:
        return _TotalsRead({}, header.problems, tuple(not_imported))

    body = [(number, values) for number, values in scan.rows if number != 1]
    not_imported.extend(_unnamed_with_data(SHEET_TOTALS, body, header.named))
    problems: list[str] = []
    declared: dict[int, int] = {}
    answered: set[int] = set()
    for number, values in body:
        raw_level = _value_at(values, header.columns["Level"])
        raw_count = _value_at(values, header.columns["Declared count"])
        if _is_blank(raw_level) and _is_blank(raw_count):
            continue
        level = _whole_number(raw_level)
        if level is None or level not in LEVELS:
            problems.append(f"Totals, row {number}: level must be 1, 2, 3 or 4.")
            continue
        count = _whole_number(raw_count)
        if level in answered:
            problems.append(f"The sheet {SHEET_TOTALS} declares level {level} more than once.")
        elif count is None or count < 0:
            problems.append(
                f"Totals, row {number}: the declared count for level {level} "
                "must be a whole number, zero or more."
            )
        else:
            declared[level] = count
        answered.add(level)
    if scan.limit is not None:
        problems.append(scan.limit)
    problems.extend(
        f"The sheet {SHEET_TOTALS} does not declare level {level}."
        for level in LEVELS
        if level not in answered
    )
    return _TotalsRead(declared, tuple(problems), tuple(not_imported))


# --- Shared reading helpers -----------------------------------------------------------------


def _scan_sheet(sheet: Any, name: str) -> _Scan:
    """The rows that hold something, with their real sheet row numbers.

    The sheet's own size record is dropped: some programs write it wrongly, and openpyxl would
    then cut cells off. Reading stops at the first content past the row cap, and when the cells
    read pass the cell cap, so the time spent is bounded by the caps and not by the file.
    """
    sheet.reset_dimensions()
    last_allowed = MAX_IMPORT_ROWS + 1
    rows: list[tuple[int, tuple[Any, ...]]] = []
    cells = 0
    for number, values in enumerate(sheet.iter_rows(values_only=True), start=1):
        if number > _EXCEL_ROW_CEILING:
            break
        cells += len(values)
        if cells > MAX_IMPORT_CELLS:
            return _Scan(tuple(rows), f"The sheet {name} holds more than {MAX_IMPORT_CELLS} cells.")
        if all(_is_blank(value) for value in values):
            continue
        if number > last_allowed:
            return _Scan(tuple(rows), f"The sheet {name} has more than {MAX_IMPORT_ROWS} rows.")
        rows.append((number, tuple(values)))
    return _Scan(tuple(rows), None)


def _read_header(sheet: str, header: tuple[Any, ...], required: Sequence[str]) -> _Header:
    wanted = {_key(name) for name in required}
    found: dict[str, list[int]] = defaultdict(list)
    extras: list[str] = []
    named: set[int] = set()
    for position, raw in enumerate(header):
        if _is_blank(raw):
            continue
        named.add(position)
        if _key(str(raw)) in wanted:
            found[_key(str(raw))].append(position)
        else:
            extras.append(f'column "{_label(raw)}" of sheet "{sheet}"')
    problems: list[str] = []
    columns: dict[str, int] = {}
    for name in required:
        positions = found.get(_key(name), [])
        if not positions:
            problems.append(f"The sheet {sheet} has no column {name}.")
        elif len(positions) > 1:
            problems.append(f"The sheet {sheet} has the column {name} more than once.")
        else:
            columns[name] = positions[0]
    return _Header(columns, tuple(problems), tuple(extras), frozenset(named))


def _find_sheet(names: Sequence[str], wanted: str) -> str | None:
    return next((name for name in names if _key(name) == _key(wanted)), None)


def _value_at(values: tuple[Any, ...], position: int) -> Any:
    return values[position] if position < len(values) else None


def _is_blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not _strip_controls(value).strip())


def _strip_controls(text: str) -> str:
    """Tabs and line breaks become a space; every other control character is dropped."""
    return "".join(
        " " if character in _WHITESPACE_CONTROLS else character
        for character in text
        if character in _WHITESPACE_CONTROLS or unicodedata.category(character) != "Cc"
    )


def _key(text: str) -> str:
    """A name compared without case or spacing differences."""
    return " ".join(_strip_controls(text).split()).casefold()


def _label(value: object) -> str:
    """Text taken from a file, made short enough to quote in a message."""
    text = " ".join(_strip_controls(str(value)).split())
    return text if len(text) <= _LABEL_LENGTH else f"{text[: _LABEL_LENGTH - 3]}..."


def _plain_text(raw: object) -> str | None:
    """The text a cell holds, trimmed. None when the cell holds something that is not safely text.

    A number written as an ID could have lost digits ("1.10" becomes 1.1), so a fraction, a date
    or a yes/no value is refused rather than guessed at. Whole numbers are accepted.
    """
    if raw is None:
        return ""
    if isinstance(raw, str):
        return _strip_controls(raw).strip()
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return str(raw)
    if isinstance(raw, float) and raw.is_integer():
        return str(int(raw))
    return None


def _whole_number(raw: object) -> int | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        return int(raw) if raw.is_integer() else None
    if isinstance(raw, str):
        text = _strip_controls(raw).strip()
        return int(text) if _WHOLE_NUMBER.fullmatch(text) else None
    return None


# --- The template and the export ------------------------------------------------------------


@dataclass(frozen=True)
class ExportNode:
    id: str
    level: int
    name: str
    parent_id: str | None
    why: str | None
    status: str
    origin: str
    basis: str
    provenance: str


@dataclass(frozen=True)
class ExportAbout:
    """The About sheet, and the first page of the PDF. `generated_on` is an ISO date given by the
    caller: no clock is read.

    state    Hypothesis (generated, not confirmed), Supplied (imported or reference, not confirmed),
             Baseline (confirmed and frozen) or Draft (a later version opened from a baseline)
    The fields below are optional and have defaults, so earlier callers are unchanged. The PDF band
    reads them; the About sheet reads only `baseline_version`.
    origin_note       for a Baseline or a Draft: how the map began, so the PDF can say it again
    live_items        a supplied map that a live Refine run has added items to: the PDF says so
    frozen_on         for a Baseline: the ISO date it was frozen
    baseline_version  for a Draft: the version that is the frozen baseline
    source_file       for an imported model: the name of the file it came from
    """

    initiative: str
    deliverable: str
    version: str
    state: Literal["Hypothesis", "Supplied", "Baseline", "Draft"]
    mode_badge: Literal["Reference run", "Live", "Not applicable"]
    confidential: bool
    generated_on: str
    origin_note: Literal["Hypothesis", "Supplied"] | None = None
    live_items: bool = False
    frozen_on: str | None = None
    baseline_version: str | None = None
    source_file: str | None = None


def build_template() -> bytes:
    """The downloadable import template: the product's own layout with plainly synthetic rows.

    It holds exactly the sheets Model and Totals, so it can be imported as it is.
    """
    workbook = _new_workbook()
    model = workbook.active
    model.title = SHEET_MODEL
    _write_row(model, 1, MODEL_COLUMNS, header=True)
    for index, (item_id, level, name, parent) in enumerate(_TEMPLATE_ROWS, start=2):
        _write_row(model, index, (item_id, level, name, parent))
    _set_widths(model, (14, 8, 50, 14))
    counts = {level: sum(1 for row in _TEMPLATE_ROWS if row[1] == level) for level in LEVELS}
    _write_totals(workbook.create_sheet(SHEET_TOTALS), counts)
    return _finish(workbook)


def build_export(nodes: Sequence[ExportNode], about: ExportAbout) -> bytes:
    """The flat export of a map: Model, Totals and About. Same inputs, same bytes."""
    ordered = _tree_order(nodes)
    workbook = _new_workbook()
    model = workbook.active
    model.title = SHEET_MODEL
    _write_row(model, 1, (*MODEL_COLUMNS, *EXPORT_ONLY_COLUMNS), header=True)
    for index, node in enumerate(ordered, start=2):
        _write_row(
            model,
            index,
            (
                node.id,
                node.level,
                node.name,
                node.parent_id,
                _recorded(node.why),
                _recorded(node.status),
                _recorded(node.origin),
                _recorded(node.basis),
                _recorded(node.provenance),
            ),
        )
    _set_widths(model, (14, 8, 50, 14, 60, 12, 12, 10, 12))
    model.freeze_panes = "A2"
    counts = {level: sum(1 for node in ordered if node.level == level) for level in LEVELS}
    _write_totals(workbook.create_sheet(SHEET_TOTALS), counts)
    _write_about(workbook.create_sheet(SHEET_ABOUT), about, counts, len(ordered))
    return _finish(workbook)


def _recorded(text: str | None) -> str:
    """A blank value is "Not recorded", never an empty cell or an invented value (rule 1)."""
    return text if text is not None and text.strip() else NOT_RECORDED


def export_order(nodes: Sequence[ExportNode]) -> list[ExportNode]:
    """The order every download lists a map in (the .xlsx and the PDF): parents before children,
    siblings as given, every node exactly once."""
    return _tree_order(nodes)


def _tree_order(nodes: Sequence[ExportNode]) -> list[ExportNode]:
    """Parents before children, siblings in the order given. Every node appears exactly once.

    A node whose parent is not in the list is placed with the top-level nodes, and nodes caught
    in a loop of parents follow at the end, so nothing is dropped from an export.
    """
    known = {node.id for node in nodes}
    children: dict[str | None, list[int]] = defaultdict(list)
    for index, node in enumerate(nodes):
        has_parent = node.parent_id in known and node.parent_id != node.id
        children[node.parent_id if has_parent else None].append(index)
    ordered: list[int] = []
    seen: set[int] = set()
    stack = list(reversed(children[None]))
    while stack:
        index = stack.pop()
        if index in seen:
            continue
        seen.add(index)
        ordered.append(index)
        stack.extend(reversed(children.get(nodes[index].id, [])))
    ordered.extend(index for index in range(len(nodes)) if index not in seen)
    return [nodes[index] for index in ordered]


def _new_workbook() -> Any:
    workbook = Workbook()
    workbook.properties.creator = _CREATOR
    workbook.properties.lastModifiedBy = _CREATOR
    workbook.properties.created = _FIXED_TIME
    workbook.properties.modified = _FIXED_TIME
    return workbook


def _write_totals(sheet: Any, counts: dict[int, int]) -> None:
    _write_row(sheet, 1, TOTALS_COLUMNS, header=True)
    for index, level in enumerate(LEVELS, start=2):
        _write_row(sheet, index, (level, counts[level]))
    _set_widths(sheet, (10, 16))


def _write_about(sheet: Any, about: ExportAbout, counts: dict[int, int], total: int) -> None:
    rows: list[tuple[str, str | int]] = [
        ("Initiative", about.initiative),
        ("Deliverable", about.deliverable),
        ("Version", about.version),
        ("State", about.state),
        *(
            [("Frozen baseline", f"Version {about.baseline_version}")]
            if about.state == "Draft" and about.baseline_version
            else []
        ),
        ("Reference run or Live", about.mode_badge),
        *((f"Level {level} count", counts[level]) for level in LEVELS),
        ("Total count", total),
        ("Date", about.generated_on),
    ]
    if about.confidential:
        rows.append(("Handling", CONFIDENTIAL_MARKING))
    for index, (key, value) in enumerate(rows, start=1):
        _write_row(sheet, index, (key, value))
        sheet.cell(row=index, column=1).font = Font(bold=True)
    _set_widths(sheet, (24, 60))


def _write_row(
    sheet: Any, row: int, values: Sequence[str | int | None], header: bool = False
) -> None:
    for column, value in enumerate(values, start=1):
        if value is None:
            continue
        if isinstance(value, int):
            sheet.cell(row=row, column=column, value=value)
        else:
            _put_text(sheet, row, column, value)
        if header:
            sheet.cell(row=row, column=column).font = Font(bold=True)


def _put_text(sheet: Any, row: int, column: int, text: str) -> None:
    """Write a text so that no program can run it: always a string cell, quote-prefixed if risky."""
    clean = _strip_controls(text)
    if not clean:
        return
    cell = sheet.cell(row=row, column=column)
    cell.value = clean
    cell.data_type = "s"
    if _FORMULA_START.match(clean):
        cell.quotePrefix = True


def _set_widths(sheet: Any, widths: Sequence[int]) -> None:
    for column, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width


def _finish(workbook: Any) -> bytes:
    """Serialise, then rewrite the zip so the bytes depend only on the content.

    openpyxl's own save stamps the current time on the file and on every entry. Its writer class
    does not, so the workbook is written through that, and the entries are rewritten in a fixed
    order with a fixed date.
    """
    buffer = io.BytesIO()
    archive = zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED)
    ExcelWriter(workbook, archive).save()
    return _fixed_zip(buffer.getvalue())


def _fixed_zip(raw: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(raw)) as source:
        names = sorted(source.namelist(), key=lambda name: (name != "[Content_Types].xml", name))
        parts = [(name, source.read(name)) for name in names]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as target:
        for name, content in parts:
            info = zipfile.ZipInfo(name, date_time=_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 0
            target.writestr(info, content, compresslevel=_ZIP_COMPRESSION_LEVEL)
    return buffer.getvalue()
