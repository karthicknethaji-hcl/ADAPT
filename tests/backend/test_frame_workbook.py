"""The capability-map workbook: import, template and export (M4 slice 4).

Stories: F3 (import a model, FRM-06 to 08), F5 (the confirmed map and its download, FRM-18,
FRM-21), S-F2 (honest blanks). The importer is also tested as the first place an untrusted file
meets the product (CLAUDE.md rule 5). Synthetic data only: every name below is made up for the
test. Workbooks are built in memory with openpyxl.
"""

import io
import re
import zipfile
from collections.abc import Mapping, Sequence
from dataclasses import replace

import pytest
from openpyxl import Workbook, load_workbook  # type: ignore[import-untyped]

from frame import workbook as workbook_module
from frame.workbook import (
    MAX_IMPORT_BYTES,
    MAX_IMPORT_ROWS,
    MAX_UNPACKED_BYTES,
    NOT_XLSX,
    UNREADABLE,
    ExportAbout,
    ExportNode,
    ImportedNode,
    ImportResult,
    build_export,
    build_template,
    read_model,
)

HEADER: list[object] = ["ID", "Level", "Name", "Parent ID"]
ROOT: list[object] = ["1", 1, "Root", None]
GROUP: list[object] = ["1.1", 2, "Group A", "1"]
CAPABILITY: list[object] = ["1.1.1", 3, "Capability A", "1.1"]
SUB_A: list[object] = ["1.1.1.1", 4, "Sub A", "1.1.1"]
SUB_B: list[object] = ["1.1.1.2", 4, "Sub B", "1.1.1"]
GOOD_ROWS: list[list[object]] = [ROOT, GROUP, CAPABILITY, SUB_A, SUB_B]
TOTALS_HEADER: list[object] = ["Level", "Declared count"]
GOOD_TOTALS: list[list[object]] = [TOTALS_HEADER, [1, 1], [2, 1], [3, 1], [4, 2]]
BLANK: list[object] = [None, None, None, None]


class Formula(str):
    """A cell value written as a real formula, which the importer must never evaluate."""


def make_xlsx(sheets: Mapping[str, Sequence[Sequence[object]]]) -> bytes:
    """A workbook in memory. Strings are stored as text, so '=1+1' stays text, unless Formula."""
    book = Workbook()
    book.remove(book.active)
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row_number, values in enumerate(rows, start=1):
            for column, value in enumerate(values, start=1):
                if value is None:
                    continue
                cell = sheet.cell(row=row_number, column=column, value=value)
                if isinstance(value, str) and not isinstance(value, Formula):
                    cell.data_type = "s"
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def import_bytes(
    rows: Sequence[Sequence[object]] | None = None,
    totals: Sequence[Sequence[object]] | None = None,
    extra: Mapping[str, Sequence[Sequence[object]]] | None = None,
    header: Sequence[object] = HEADER,
) -> bytes:
    sheets: dict[str, Sequence[Sequence[object]]] = {
        "Model": [header, *(GOOD_ROWS if rows is None else rows)],
        "Totals": GOOD_TOTALS if totals is None else totals,
    }
    sheets.update(extra or {})
    return make_xlsx(sheets)


def read(
    rows: Sequence[Sequence[object]] | None = None,
    totals: Sequence[Sequence[object]] | None = None,
) -> ImportResult:
    return read_model(import_bytes(rows, totals))


def totals_with_level_4(declared: object) -> list[list[object]]:
    return [TOTALS_HEADER, [1, 1], [2, 1], [3, 1], [4, declared]]


def rewrite_zip(data: bytes, changes: Mapping[str, bytes | None]) -> bytes:
    """The same package with some entries replaced, added (bytes) or removed (None)."""
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(out, "w") as target:
        for info in source.infolist():
            if info.filename in changes:
                continue
            target.writestr(info.filename, source.read(info.filename), zipfile.ZIP_DEFLATED)
        for name, content in changes.items():
            if content is not None:
                target.writestr(name, content, zipfile.ZIP_DEFLATED)
    return out.getvalue()


def zip_entries(data: bytes) -> dict[str, bytes]:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


# --- Import: the good file ------------------------------------------------------------------


def test_F3_a_well_formed_workbook_imports_with_ids_levels_names_parents_and_rows() -> None:
    result = read()
    assert result.ok
    assert result.problems == ()
    assert result.nodes == (
        ImportedNode("1", 1, "Root", None, 2),
        ImportedNode("1.1", 2, "Group A", "1", 3),
        ImportedNode("1.1.1", 3, "Capability A", "1.1", 4),
        ImportedNode("1.1.1.1", 4, "Sub A", "1.1.1", 5),
        ImportedNode("1.1.1.2", 4, "Sub B", "1.1.1", 6),
    )
    assert result.counts == {1: 1, 2: 1, 3: 1, 4: 2}
    assert result.declared == {1: 1, 2: 1, 3: 1, 4: 2}
    assert result.not_imported == ()
    assert result.warnings == ()


def test_F3_header_and_sheet_names_match_without_case_or_extra_spaces() -> None:
    data = make_xlsx(
        {
            "model": [[" id ", "LEVEL", "Name  ", "parent   id"], *GOOD_ROWS],
            "TOTALS": [["  level", "declared COUNT"], *GOOD_TOTALS[1:]],
        }
    )
    result = read_model(data)
    assert result.ok
    assert len(result.nodes) == 5
    assert result.not_imported == ()


def test_F3_a_name_is_trimmed_and_blank_rows_between_data_are_skipped() -> None:
    rows: list[list[object]] = [
        ["1", 1, "  Root with spaces  ", None],
        BLANK,
        ["   ", None, "  ", None],
        GROUP,
        BLANK,
        CAPABILITY,
        SUB_A,
        SUB_B,
    ]
    result = read(rows)
    assert result.ok
    assert result.nodes[0].name == "Root with spaces"
    assert [node.row for node in result.nodes] == [2, 5, 7, 8, 9]


def test_F3_numbers_in_id_level_and_parent_cells_are_read_as_written() -> None:
    rows: list[list[object]] = [
        [1, 1, "Root", None],
        [11.0, "2", "Group", 1],
        ["1.1.1", 3.0, "Capability", 11],
    ]
    result = read(rows, [TOTALS_HEADER, [1, 1], [2, 1], [3, 1], [4, 0]])
    assert result.ok
    assert [(n.id, n.level, n.parent_id) for n in result.nodes] == [
        ("1", 1, None),
        ("11", 2, "1"),
        ("1.1.1", 3, "11"),
    ]


def test_F3_an_id_that_is_a_fraction_is_refused_because_digits_could_be_lost() -> None:
    rows: list[list[object]] = [ROOT, [1.5, 2, "Group", "1"], ["1.2", 2, "Group B", 1.5]]
    result = read(rows, [TOTALS_HEADER, [1, 1], [2, 2], [3, 0], [4, 0]])
    assert result.problems == (
        "Row 3: the ID is not plain text. Format the ID column as text.",
        "Row 4: the Parent ID is not plain text. Format the Parent ID column as text.",
    )


# --- Import: counts, extra columns and sheets -----------------------------------------------


def test_F3_a_declared_total_that_differs_names_the_level_and_both_numbers_and_keeps_nothing() -> (
    None
):
    result = read(totals=totals_with_level_4(33))
    assert not result.ok
    assert result.problems == ("The file says 33 level 4 items and holds 2.",)
    assert result.nodes == ()
    assert result.counts == {1: 1, 2: 1, 3: 1, 4: 2}
    assert result.declared[4] == 33


def test_F3_a_declared_total_of_one_says_item_not_items() -> None:
    result = read(totals=totals_with_level_4(1))
    assert result.problems == ("The file says 1 level 4 item and holds 2.",)


def test_F3_extra_columns_and_extra_sheets_are_listed_as_not_imported() -> None:
    rows: list[list[object]] = [[*row, "someone"] for row in GOOD_ROWS]
    data = import_bytes(
        rows,
        extra={"Notes": [["free text"]], "Archive": [["more"]]},
        header=[*HEADER, "Owner"],
    )
    result = read_model(data)
    assert result.ok
    assert result.not_imported == (
        'sheet "Notes"',
        'sheet "Archive"',
        'column "Owner" of sheet "Model"',
    )
    assert len(result.nodes) == 5


def test_F3_an_extra_column_on_the_totals_sheet_is_listed_too() -> None:
    totals: list[list[object]] = [[*TOTALS_HEADER, "Comment"], *GOOD_TOTALS[1:]]
    result = read(totals=totals)
    assert result.ok
    assert result.not_imported == ('column "Comment" of sheet "Totals"',)


def test_F3_a_column_with_no_heading_on_the_totals_sheet_is_listed_too() -> None:
    totals: list[list[object]] = [
        [*GOOD_TOTALS[0], None, None],
        *[[*row, None, "x"] for row in GOOD_TOTALS[1:]],
    ]
    result = read(totals=totals)
    assert result.ok
    assert result.not_imported == ('the unnamed column D of sheet "Totals"',)


def test_F3_a_column_with_no_heading_is_listed_when_it_holds_data() -> None:
    rows: list[list[object]] = [[*ROOT, "stray"], *GOOD_ROWS[1:]]
    result = read_model(import_bytes(rows, header=[*HEADER, None]))
    assert result.ok
    assert result.not_imported == ('the unnamed column E of sheet "Model"',)


# --- Import: what makes a file refused ------------------------------------------------------


def test_F3_a_missing_parent_id_column_is_named_and_nothing_is_kept() -> None:
    rows: list[list[object]] = [row[:3] for row in GOOD_ROWS]
    result = read_model(import_bytes(rows, header=HEADER[:3]))
    assert result.problems == ("The sheet Model has no column Parent ID.",)
    assert result.nodes == ()
    assert result.counts == {1: 0, 2: 0, 3: 0, 4: 0}
    assert result.declared == {1: 1, 2: 1, 3: 1, 4: 2}


def test_F3_a_column_that_appears_twice_is_named() -> None:
    result = read_model(import_bytes(header=[*HEADER, "name"]))
    assert result.problems == ("The sheet Model has the column Name more than once.",)


def test_F3_a_missing_sheet_is_named() -> None:
    only_model = read_model(make_xlsx({"Model": [HEADER, *GOOD_ROWS]}))
    assert only_model.problems == ("The workbook has no sheet named Totals.",)
    assert only_model.declared == {}
    only_totals = read_model(make_xlsx({"Totals": GOOD_TOTALS}))
    assert only_totals.problems == ("The workbook has no sheet named Model.",)
    assert only_totals.counts == {1: 0, 2: 0, 3: 0, 4: 0}


def test_F3_a_duplicate_id_names_the_row_and_the_first_use() -> None:
    result = read([ROOT, GROUP, CAPABILITY, SUB_A, ["1.1.1.1", 4, "Sub B", "1.1.1"]])
    assert result.problems == ("Row 6: the ID 1.1.1.1 is already used on row 5.",)
    assert result.nodes == ()


def test_F3_a_parent_two_levels_up_is_refused() -> None:
    result = read([ROOT, GROUP, CAPABILITY, SUB_A, ["1.1.1.2", 4, "Sub B", "1.1"]])
    assert result.problems == ("Row 6: the parent 1.1 is not on level 3.",)


def test_F3_a_parent_that_does_not_exist_is_named() -> None:
    result = read([ROOT, GROUP, CAPABILITY, SUB_A, ["1.1.1.2", 4, "Sub B", "9.9"]])
    assert result.problems == ("Row 6: the parent 9.9 does not exist.",)


def test_F3_a_level_1_item_with_a_parent_and_a_deeper_item_without_one_are_refused() -> None:
    with_parent = read([["1", 1, "Root", "1.1"], *GOOD_ROWS[1:]])
    assert with_parent.problems == ("Row 2: a level 1 item cannot have a parent.",)
    without_parent = read([ROOT, ["1.1", 2, "Group A", None], *GOOD_ROWS[2:]])
    assert without_parent.problems == ("Row 3: a level 2 item needs a parent.",)


def test_F3_two_roots_and_no_root_are_both_refused() -> None:
    two = read(
        [*GOOD_ROWS, ["2", 1, "Second root", None]],
        [TOTALS_HEADER, [1, 2], [2, 1], [3, 1], [4, 2]],
    )
    assert two.problems == ("There must be exactly one level 1 item.",)
    none = read([], [TOTALS_HEADER, [1, 0], [2, 0], [3, 0], [4, 0]])
    assert none.problems == ("There must be exactly one level 1 item.",)


@pytest.mark.parametrize("bad", [0, 5, -1, "x", 2.5, None, True])
def test_F3_a_level_outside_1_to_4_is_refused_with_its_row(bad: object) -> None:
    result = read([*GOOD_ROWS, ["1.2", bad, "Odd one", "1"]])
    assert result.problems == ("Row 7: level must be 1, 2, 3 or 4.",)
    assert result.nodes == ()


def test_F3_names_of_120_characters_pass_and_121_are_refused() -> None:
    long_name = "n" * 120
    rows: list[list[object]] = [ROOT, GROUP, CAPABILITY, ["1.1.1.1", 4, long_name, "1.1.1"], SUB_B]
    assert read(rows).ok
    too_long: list[list[object]] = [
        ROOT,
        GROUP,
        CAPABILITY,
        ["1.1.1.1", 4, "n" * 121, "1.1.1"],
        SUB_B,
    ]
    result = read(too_long)
    assert result.problems == ("Row 5: the name is longer than 120 characters.",)


def test_F3_an_empty_or_blank_name_and_a_missing_id_are_refused() -> None:
    rows: list[list[object]] = [ROOT, ["1.1", 2, "   ", "1"], [None, 3, "Capability A", "1.1"]]
    result = read(rows, [TOTALS_HEADER, [1, 1], [2, 1], [3, 1], [4, 0]])
    assert result.problems == (
        "Row 3: the name is empty.",
        "Row 4: the ID is empty.",
    )


def test_F3_a_very_long_id_is_refused_and_not_quoted() -> None:
    long_id = "9" * 41
    result = read([*GOOD_ROWS, [long_id, 4, "Odd", "1.1.1"]], totals_with_level_4(3))
    assert result.problems == ("Row 7: the ID is longer than 40 characters.",)
    assert long_id not in " ".join(result.problems)


def test_F3_the_list_of_problems_is_capped_and_says_how_many_were_left_out() -> None:
    bad_rows: list[list[object]] = [[f"x{n}", "bad", "Name", None] for n in range(60)]
    result = read([ROOT, *bad_rows], [TOTALS_HEADER, [1, 1], [2, 0], [3, 0], [4, 0]])
    assert len(result.problems) == 51
    assert result.problems[0] == "Row 3: level must be 1, 2, 3 or 4."
    assert result.problems[-1] == "10 more problems were not listed."
    assert not result.ok


def test_F3_problems_do_not_quote_names_or_other_cell_text() -> None:
    secret = "Confidential Name Zebra"
    rows: list[list[object]] = [
        *GOOD_ROWS,
        ["1.1.1.3", 4, secret, "9.9"],
        ["1.1.1.4", 9, secret, "1"],
    ]
    result = read(rows)
    assert not result.ok
    assert "zebra" not in " ".join(result.problems).lower()


# --- Import: totals sheet -------------------------------------------------------------------


def test_F3_totals_must_declare_every_level() -> None:
    result = read(totals=[TOTALS_HEADER, [1, 1], [2, 1], [3, 1]])
    assert result.problems == ("The sheet Totals does not declare level 4.",)
    assert result.nodes == ()


@pytest.mark.parametrize("bad", [-1, "many", 2.5, None])
def test_F3_a_declared_count_must_be_a_whole_number_of_zero_or_more(bad: object) -> None:
    result = read(totals=totals_with_level_4(bad))
    assert result.problems == (
        "Totals, row 5: the declared count for level 4 must be a whole number, zero or more.",
    )


def test_F3_a_level_declared_twice_and_a_bad_totals_level_are_named() -> None:
    twice = read(totals=[*GOOD_TOTALS, [2, 1]])
    assert twice.problems == ("The sheet Totals declares level 2 more than once.",)
    bad_level = read(totals=[*GOOD_TOTALS, [7, 1]])
    assert bad_level.problems == ("Totals, row 6: level must be 1, 2, 3 or 4.",)


def test_F3_a_missing_declared_count_column_is_named() -> None:
    result = read(totals=[["Level"], [1], [2], [3], [4]])
    assert result.problems == ("The sheet Totals has no column Declared count.",)


# --- Import: siblings that share a name are a warning, not a refusal (FRM-08) ---------------


def test_F3_two_siblings_with_the_same_name_are_a_warning_by_id_and_the_import_stands() -> None:
    rows: list[list[object]] = [
        ROOT,
        GROUP,
        CAPABILITY,
        ["1.1.1.1", 4, "Zebra", "1.1.1"],
        ["1.1.1.2", 4, "  ZEBRA ", "1.1.1"],
    ]
    result = read(rows)
    assert result.ok
    assert result.problems == ()
    assert len(result.nodes) == 5
    assert result.warnings == (
        "Two items in level 4 under 1.1.1 share a name: ids 1.1.1.1 and 1.1.1.2.",
    )
    assert "zebra" not in " ".join(result.warnings).lower()


def test_F3_three_siblings_with_one_name_give_one_warning_listing_all_ids() -> None:
    rows: list[list[object]] = [
        ROOT,
        GROUP,
        CAPABILITY,
        ["1.1.1.1", 4, "Dup", "1.1.1"],
        ["1.1.1.2", 4, "Dup", "1.1.1"],
        ["1.1.1.3", 4, "dup", "1.1.1"],
    ]
    result = read(rows, [TOTALS_HEADER, [1, 1], [2, 1], [3, 1], [4, 3]])
    assert result.ok
    assert result.warnings == (
        "3 items in level 4 under 1.1.1 share a name: ids 1.1.1.1, 1.1.1.2 and 1.1.1.3.",
    )


def test_F3_the_same_name_under_different_parents_is_not_a_warning() -> None:
    rows: list[list[object]] = [
        ROOT,
        GROUP,
        ["1.2", 2, "Group B", "1"],
        ["1.1.1", 3, "Same", "1.1"],
        ["1.2.1", 3, "Same", "1.2"],
    ]
    result = read(rows, [TOTALS_HEADER, [1, 1], [2, 2], [3, 2], [4, 0]])
    assert result.ok
    assert result.warnings == ()


def test_F3_a_warning_never_makes_a_file_ok_that_has_a_problem() -> None:
    rows: list[list[object]] = [ROOT, ["1.1", 2, "Same", "1"], ["1.2", 2, "Same", "1"]]
    result = read(rows)
    assert not result.ok
    assert len(result.warnings) == 1
    assert result.nodes == ()


# --- Import: the file is untrusted ----------------------------------------------------------


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"ID,Level,Name,Parent ID\n1,1,Root,\n",
        b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 64,
        b"%PDF-1.7\n",
        b"PK\x03\x04",
    ],
    ids=["empty", "csv", "xls", "pdf", "bare-signature"],
)
def test_F3_something_that_is_not_an_xlsx_workbook_gives_one_plain_problem(data: bytes) -> None:
    result = read_model(data)
    assert not result.ok
    assert result.problems in ((NOT_XLSX,), (UNREADABLE,))
    if not data.startswith(b"PK"):
        assert result.problems == (NOT_XLSX,)
    assert result.nodes == ()


def test_F3_a_zip_that_is_not_a_workbook_is_not_an_xlsx() -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("word/document.xml", "<w/>")
        archive.writestr("[Content_Types].xml", "<Types/>")
    assert read_model(out.getvalue()).problems == (NOT_XLSX,)


def test_F3_a_macro_enabled_workbook_is_refused() -> None:
    good = import_bytes()
    content_types = zip_entries(good)["[Content_Types].xml"]
    macro_type = content_types.replace(
        b"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
        b"application/vnd.ms-excel.sheet.macroEnabled.main+xml",
    )
    assert macro_type != content_types
    as_xlsm = rewrite_zip(good, {"[Content_Types].xml": macro_type})
    assert read_model(as_xlsm).problems == (NOT_XLSX,)
    with_macro_part = rewrite_zip(good, {"xl/vbaProject.bin": b"\x01\x02"})
    assert read_model(with_macro_part).problems == (NOT_XLSX,)


def test_F3_a_truncated_zip_says_the_file_could_not_be_read_without_a_traceback() -> None:
    good = import_bytes()
    result = read_model(good[: len(good) // 2])
    assert result.problems == (UNREADABLE,)
    assert "Traceback" not in " ".join(result.problems)


def test_F3_a_workbook_with_damaged_xml_inside_a_valid_zip_is_not_readable() -> None:
    damaged = rewrite_zip(import_bytes(), {"xl/workbook.xml": b"<not-closed"})
    assert read_model(damaged).problems == (UNREADABLE,)
    sheet_damaged = rewrite_zip(
        import_bytes(), {"xl/worksheets/sheet1.xml": b"<worksheet><sheetData"}
    )
    assert read_model(sheet_damaged).problems == (UNREADABLE,)


@pytest.mark.parametrize(
    "replacement",
    [b'<dimension ref="A1"/>', b""],
    ids=["size-says-one-cell", "size-missing"],
)
def test_F3_a_wrong_or_missing_size_record_does_not_cut_cells_off(replacement: bytes) -> None:
    good = import_bytes()
    sheet_xml = zip_entries(good)["xl/worksheets/sheet1.xml"]
    changed = re.sub(rb'<dimension ref="[^"]*"\s*/>', replacement, sheet_xml)
    assert changed != sheet_xml
    result = read_model(rewrite_zip(good, {"xl/worksheets/sheet1.xml": changed}))
    assert result.ok
    assert len(result.nodes) == 5
    assert result.counts == {1: 1, 2: 1, 3: 1, 4: 2}


def test_F3_a_file_over_the_size_limit_is_refused_before_it_is_opened() -> None:
    assert MAX_IMPORT_BYTES == 5 * 1024 * 1024
    result = read_model(b"PK\x03\x04" + b"\0" * MAX_IMPORT_BYTES)
    assert result.problems == ("The file is larger than 5 MB.",)


def test_F3_a_zip_bomb_is_refused_by_its_unpacked_size() -> None:
    bomb = rewrite_zip(import_bytes(), {"xl/media/blob.bin": b"\0" * (MAX_UNPACKED_BYTES + 1)})
    assert len(bomb) < MAX_IMPORT_BYTES
    assert read_model(bomb).problems == ("The file is too large once it is unpacked.",)


def test_F3_the_row_limit_is_5000() -> None:
    assert MAX_IMPORT_ROWS == 5000


def _rows_with_children(count: int) -> list[list[object]]:
    return [ROOT, *([f"1.{n}", 2, f"Group {n}", "1"] for n in range(1, count))]


def test_F3_a_sheet_past_the_row_limit_is_refused_and_one_inside_it_is_not(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(workbook_module, "MAX_IMPORT_ROWS", 10)
    inside = read(_rows_with_children(10), [TOTALS_HEADER, [1, 1], [2, 9], [3, 0], [4, 0]])
    assert inside.ok
    past = read(_rows_with_children(11), [TOTALS_HEADER, [1, 1], [2, 10], [3, 0], [4, 0]])
    assert past.problems == ("The sheet Model has more than 10 rows.",)
    assert past.nodes == ()


def test_F3_content_after_a_run_of_blank_rows_past_the_limit_is_still_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(workbook_module, "MAX_IMPORT_ROWS", 10)
    rows: list[list[object]] = [ROOT, *([BLANK] * 20), ["1.1", 2, "Far away", "1"]]
    result = read(rows)
    assert result.problems == ("The sheet Model has more than 10 rows.",)


def test_F3_a_text_that_starts_like_a_formula_is_kept_as_data_and_never_run() -> None:
    names = ["=1+1", "+SUM(A1)", "-2+3", "@cmd", "=cmd|' /C calc'!A0"]
    rows: list[list[object]] = [
        ROOT,
        GROUP,
        CAPABILITY,
        *([f"1.1.1.{n}", 4, name, "1.1.1"] for n, name in enumerate(names, start=1)),
    ]
    result = read(rows, [TOTALS_HEADER, [1, 1], [2, 1], [3, 1], [4, 5]])
    assert result.ok
    assert [node.name for node in result.nodes[3:]] == names


def test_F3_a_real_formula_cell_is_not_evaluated() -> None:
    rows: list[list[object]] = [
        ROOT,
        GROUP,
        CAPABILITY,
        SUB_A,
        ["1.1.1.2", 4, Formula("=1+1"), "1.1.1"],
    ]
    result = read(rows)
    assert result.problems == ("Row 6: the name is empty.",)


def test_F3_control_characters_are_removed_from_names() -> None:
    names = ["A\x7fB", "Tab\there", "Line\nbreak", "N\x85EL"]
    rows: list[list[object]] = [
        ROOT,
        GROUP,
        CAPABILITY,
        *([f"1.1.1.{n}", 4, name, "1.1.1"] for n, name in enumerate(names, start=1)),
    ]
    result = read(rows, [TOTALS_HEADER, [1, 1], [2, 1], [3, 1], [4, 4]])
    assert result.ok
    assert [node.name for node in result.nodes[3:]] == ["AB", "Tab here", "Line break", "NEL"]


def test_F3_the_importer_does_not_read_the_about_sheet() -> None:
    about: list[list[object]] = [["Initiative", "Not part of the model"]]
    result = read_model(import_bytes(extra={"About": about}))
    assert result.ok
    assert result.not_imported == ('sheet "About"',)


# --- The template ---------------------------------------------------------------------------


def test_F3_the_template_is_the_same_bytes_every_time() -> None:
    assert build_template() == build_template()


def test_F3_the_template_imports_as_it_is_with_its_own_totals() -> None:
    result = read_model(build_template())
    assert result.ok
    assert result.counts == result.declared
    assert result.counts == {1: 1, 2: 1, 3: 1, 4: 2}
    assert result.not_imported == ()
    assert result.warnings == ()
    assert 4 <= len(result.nodes) <= 5


def test_F3_the_template_has_exactly_the_sheets_model_and_totals_and_plainly_synthetic_rows() -> (
    None
):
    book = load_workbook(io.BytesIO(build_template()))
    assert book.sheetnames == ["Model", "Totals"]
    assert [cell.value for cell in book["Model"][1]] == ["ID", "Level", "Name", "Parent ID"]
    assert [cell.value for cell in book["Totals"][1]] == ["Level", "Declared count"]
    names = [row[2].value for row in book["Model"].iter_rows(min_row=2)]
    assert all("example" in str(name).lower() for name in names)


# --- The export -----------------------------------------------------------------------------


def node(
    item_id: str,
    level: int,
    name: str,
    parent: str | None,
    why: str | None = "A reason",
) -> ExportNode:
    return ExportNode(
        item_id, level, name, parent, why, "proposed", "generated", "Inferred", "Automated"
    )


EXPORT_NODES = [
    node("1", 1, "Root", None, None),
    node("1.1", 2, "Group A", "1"),
    node("1.1.1", 3, "Capability A", "1.1"),
    node("1.1.1.1", 4, "Sub A", "1.1.1"),
    node("1.1.1.2", 4, "Sub B", "1.1.1"),
    node("1.2", 2, "Group B", "1"),
]
ABOUT = ExportAbout(
    initiative="Synthetic initiative",
    deliverable="Capability Map",
    version="0.1",
    state="Baseline",
    mode_badge="Live",
    confidential=False,
    generated_on="2026-11-21",
)


def sheet_values(data: bytes, title: str) -> list[list[object]]:
    book = load_workbook(io.BytesIO(data), data_only=False)
    return [[cell.value for cell in row] for row in book[title].iter_rows()]


def test_F5_the_export_has_the_flat_layout_with_the_import_columns_first() -> None:
    data = build_export(EXPORT_NODES, ABOUT)
    book = load_workbook(io.BytesIO(data))
    assert book.sheetnames == ["Model", "Totals", "About"]
    model = sheet_values(data, "Model")
    assert model[0] == [
        "ID", "Level", "Name", "Parent ID", "Why", "Status", "Origin", "Basis", "Provenance",
    ]  # fmt: skip
    assert model[1] == [
        "1",
        1,
        "Root",
        None,
        "Not recorded",
        "proposed",
        "generated",
        "Inferred",
        "Automated",
    ]
    assert model[2][:5] == ["1.1", 2, "Group A", "1", "A reason"]
    assert len(model) == 1 + len(EXPORT_NODES)
    assert sheet_values(data, "Totals") == [
        ["Level", "Declared count"],
        [1, 1],
        [2, 2],
        [3, 1],
        [4, 2],
    ]


def test_F5_the_about_sheet_states_what_the_file_is_and_never_reads_the_clock() -> None:
    data = build_export(EXPORT_NODES, ABOUT)
    assert sheet_values(data, "About") == [
        ["Initiative", "Synthetic initiative"],
        ["Deliverable", "Capability Map"],
        ["Version", "0.1"],
        ["State", "Baseline"],
        ["Reference run or Live", "Live"],
        ["Level 1 count", 1],
        ["Level 2 count", 2],
        ["Level 3 count", 1],
        ["Level 4 count", 2],
        ["Total count", 6],
        ["Date", "2026-11-21"],
    ]


def test_F5_the_about_sheet_of_a_draft_says_draft_and_names_the_frozen_baseline() -> None:
    draft = ExportAbout(
        "Synthetic initiative", "Capability Map", "0.2", "Draft", "Live", False, "2026-11-21",
        origin_note="Hypothesis", baseline_version="0.1",
    )  # fmt: skip
    rows = sheet_values(build_export(EXPORT_NODES, draft), "About")
    assert rows[2:5] == [["Version", "0.2"], ["State", "Draft"], ["Frozen baseline", "Version 0.1"]]
    # no other state adds that row, and a Draft without a baseline named does not invent one
    others = [
        replace(draft, state="Hypothesis"),
        replace(draft, state="Supplied"),
        replace(draft, state="Baseline"),
        replace(draft, baseline_version=None),
    ]
    for other in others:
        about_rows = sheet_values(build_export(EXPORT_NODES, other), "About")
        assert all(row[0] != "Frozen baseline" for row in about_rows)


def test_F5_the_confidential_marking_appears_only_for_the_reference_initiative() -> None:
    marked = ExportAbout(
        "Reference initiative", "Capability Map", "Not recorded", "Supplied",
        "Reference run", True, "2026-11-21",
    )  # fmt: skip
    rows = sheet_values(build_export(EXPORT_NODES, marked), "About")
    assert ["Handling", "BASF-confidential working data; not hosted"] in rows
    assert ["Reference run or Live", "Reference run"] in rows
    plain = sheet_values(build_export(EXPORT_NODES, ABOUT), "About")
    assert all(row[0] != "Handling" for row in plain)


def test_S_F2_a_blank_value_is_written_as_not_recorded_never_empty() -> None:
    blank = ExportNode("1", 1, "Root", None, "   ", "", "generated", "Inferred", "Automated")
    model = sheet_values(build_export([blank], ABOUT), "Model")
    assert model[1] == [
        "1",
        1,
        "Root",
        None,
        "Not recorded",
        "Not recorded",
        "generated",
        "Inferred",
        "Automated",
    ]


def test_F5_rows_follow_the_tree_with_parents_first_and_siblings_in_the_order_given() -> None:
    scrambled = [
        node("1.1.1", 3, "Deep", "1.1"),
        node("1", 1, "Root", None),
        node("1.2", 2, "Second", "1"),
        node("1.1", 2, "First", "1"),
        node("9.9.9", 3, "Orphan", "9.9"),
        node("a", 2, "Loop a", "b"),
        node("b", 2, "Loop b", "a"),
    ]
    model = sheet_values(build_export(scrambled, ABOUT), "Model")
    assert [row[0] for row in model[1:]] == ["1", "1.2", "1.1", "1.1.1", "9.9.9", "a", "b"]


def test_F5_building_the_same_export_twice_gives_the_same_bytes() -> None:
    assert build_export(EXPORT_NODES, ABOUT) == build_export(EXPORT_NODES, ABOUT)
    other = ExportAbout("Other", "Capability Map", "0.1", "Baseline", "Live", False, "2026-11-21")
    assert build_export(EXPORT_NODES, other) != build_export(EXPORT_NODES, ABOUT)


def test_F5_the_package_carries_no_clock_time_a_fixed_entry_order_and_a_fixed_creator() -> None:
    data = build_export(EXPORT_NODES, ABOUT)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        core = archive.read("docProps/core.xml")
    assert infos[0].filename == "[Content_Types].xml"
    assert {info.date_time for info in infos} == {(1980, 1, 1, 0, 0, 0)}
    assert b"Blueprint Studio" in core
    assert b"2026-01-01T00:00:00" in core
    assert read_model(data).ok


PLANTED = ["=1+1", "+SUM(A1)", "-2+3", "@cmd", "  =x", "\t=y"]


def test_F5_planted_formula_text_is_neutralised_in_names_why_and_the_about_sheet() -> None:
    nodes = [node("1", 1, PLANTED[0], None, why=PLANTED[1])]
    nodes += [
        node(f"1.{n}", 2, name, "1", why=PLANTED[(n + 2) % len(PLANTED)])
        for n, name in enumerate(PLANTED[1:], start=1)
    ]
    about = ExportAbout(
        PLANTED[4], PLANTED[2], PLANTED[3], "Hypothesis", "Live", False, "2026-11-21"
    )
    data = build_export(nodes, about)

    book = load_workbook(io.BytesIO(data), data_only=False)
    risky = 0
    for sheet in book.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                assert cell.data_type != "f", f"{sheet.title}!{cell.coordinate} is a formula"
                if isinstance(cell.value, str) and cell.value.lstrip()[:1] in {"=", "+", "-", "@"}:
                    risky += 1
                    assert cell.data_type == "s"
                    assert cell.quotePrefix
    assert risky >= 12
    assert book["Model"]["C2"].value == "=1+1"
    assert book["Model"]["C6"].value == "  =x"
    assert book["Model"]["C7"].value == " =y"
    assert book["About"]["B1"].value == "  =x"

    for name, content in zip_entries(data).items():
        if name.startswith("xl/worksheets/"):
            assert b"<f>" not in content and b"<f " not in content, name


def test_F5_a_safe_text_gets_no_quote_prefix() -> None:
    book = load_workbook(io.BytesIO(build_export(EXPORT_NODES, ABOUT)), data_only=False)
    assert not book["Model"]["C2"].quotePrefix
    assert book["Model"]["C2"].data_type == "s"


def test_F5_export_then_import_returns_identical_ids_levels_names_parents_and_counts() -> None:
    names = [
        "=Root of all",
        "-Dash first",
        "+Plus first",
        "@At first",
        "Überprüfung 資材管理",
        "a, b; c",
    ]
    nodes = [
        node("1", 1, names[0], None, why="=why"),
        node("1.1", 2, names[1], "1"),
        node("1.2", 2, names[2], "1"),
        node("1.1.1", 3, names[3], "1.1"),
        node("1.1.1.1", 4, names[4], "1.1.1"),
        node("1.1.1.2", 4, names[5], "1.1.1"),
    ]
    result = read_model(build_export(nodes, ABOUT))
    assert result.ok, result.problems
    ordered = ["1", "1.1", "1.1.1", "1.1.1.1", "1.1.1.2", "1.2"]
    expected = {n.id: (n.id, n.level, n.name, n.parent_id) for n in nodes}
    assert [(n.id, n.level, n.name, n.parent_id) for n in result.nodes] == [
        expected[item_id] for item_id in ordered
    ]
    assert result.counts == {1: 1, 2: 2, 3: 1, 4: 2}
    assert result.declared == result.counts
    assert result.not_imported == (
        'sheet "About"',
        'column "Why" of sheet "Model"',
        'column "Status" of sheet "Model"',
        'column "Origin" of sheet "Model"',
        'column "Basis" of sheet "Model"',
        'column "Provenance" of sheet "Model"',
    )


def test_F5_control_characters_in_a_stored_name_do_not_stop_the_export() -> None:
    nodes = [node("1", 1, "Root\x00\x07 name", None), node("1.1", 2, "Group", "1")]
    result = read_model(build_export(nodes, ABOUT))
    assert result.nodes[0].name == "Root name"


def test_F5_an_empty_map_still_exports_a_valid_workbook() -> None:
    data = build_export([], ABOUT)
    assert sheet_values(data, "Totals")[1:] == [[1, 0], [2, 0], [3, 0], [4, 0]]
    assert read_model(data).problems == ("There must be exactly one level 1 item.",)
