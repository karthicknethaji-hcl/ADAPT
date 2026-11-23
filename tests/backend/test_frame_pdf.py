"""The PDF download of a capability map (M4b slice 6; spec 04 FRM-21; DR-1; design brief
docs/checks/M4b-pdf-design-brief.md).

Stories: F5 (the map, its states and its download), S-F3 (Reference run and Live badges and the
confidential marking on every page), S-F8 (one look: one embedded font, the 9 pt floor, the
margins), A2 (planted faults: a map's text is data and never changes the document), FRM-21 (the
download and its route). The file is read back with pypdf, a dev dependency; sizes and positions
come from its text visitor. Synthetic data only.
"""

import hashlib
import io
import json
import math
import os
import re
import socket
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from reportlab.pdfgen import canvas  # type: ignore[import-untyped]

from app.main import create_app
from frame.errors import NoSuchMap
from frame.models import FrameInputs
from frame.pdf import PLACEHOLDER, PdfInputError, build_pdf, counts_line
from frame.service import counts_summary
from frame.workbook import (
    CONFIDENTIAL_MARKING,
    ExportAbout,
    ExportNode,
    build_template,
    export_order,
    read_model,
)
from tests.backend.frame_support import PROMPT_DIR, FrameRig, raw_reference_nodes, reply
from tests.backend.helpers import loopback_client, make_settings
from tests.backend.runs_support import FakeGateway, result

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
FONT_DIR = BACKEND / "frame" / "fonts"
MARGIN = 15 * 72 / 25.4
PAGE_HEIGHT = 595.28
ALLOWED_SIZES = {9.0, 10.0, 12.0, 14.0, 18.0}

HYPOTHESIS = "Hypothesis. From industry knowledge, not from the client's documents. Not validated."
SUPPLIED = "Supplied model, imported as given. Not validated."


# --- Helpers --------------------------------------------------------------------------------


def ex(
    item_id: str, level: int, name: str, parent: str | None, why: str | None = "A reason"
) -> ExportNode:
    return ExportNode(
        item_id, level, name, parent, why, "proposed", "generated", "Inferred", "Automated"
    )


def tree(groups: int = 2, capabilities: int = 2, subs: int = 2) -> list[ExportNode]:
    """A valid four-level map: one root, then groups, capabilities and sub-capabilities."""
    nodes = [ex("1", 1, "Equipment loans", None, None)]
    for g in range(1, groups + 1):
        nodes.append(ex(f"1.{g}", 2, f"Group number {g}", "1"))
        for c in range(1, capabilities + 1):
            nodes.append(ex(f"1.{g}.{c}", 3, f"Capability {g} and {c}", f"1.{g}"))
            for s in range(1, subs + 1):
                nodes.append(ex(f"1.{g}.{c}.{s}", 4, f"Sub item {g} {c} {s}", f"1.{g}.{c}"))
    return nodes


def counts_of(nodes: list[ExportNode]) -> dict[int, int]:
    return {level: sum(1 for node in nodes if node.level == level) for level in (1, 2, 3, 4)}


def about(state: str = "Hypothesis", **changes: Any) -> ExportAbout:
    values: dict[str, Any] = {
        "initiative": "Synthetic initiative",
        "deliverable": "Capability Map",
        "version": "Not confirmed",
        "state": state,
        "mode_badge": "Live",
        "confidential": False,
        "generated_on": "2026-11-21",
    }
    return ExportAbout(**{**values, **changes})


def make(
    nodes: list[ExportNode] | None = None,
    about_: ExportAbout | None = None,
    framework: str | None = None,
) -> bytes:
    """Build a PDF. SOURCE_DATE_EPOCH, which ReportLab honours, is cleared for the build."""
    built = tree() if nodes is None else nodes
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("SOURCE_DATE_EPOCH", raising=False)
        return build_pdf(built, about_ or about(), framework, counts_of(built))


def flat(text: str) -> str:
    return " ".join(text.split())


def page_texts(data: bytes) -> list[str]:
    return [flat(page.extract_text()) for page in PdfReader(io.BytesIO(data)).pages]


@dataclass(frozen=True)
class Run:
    page: int
    text: str
    size: float
    x: float
    y: float


def runs_of(data: bytes) -> list[Run]:
    """Every shown piece of text with its page, size in points and position."""
    found: list[Run] = []
    for number, page in enumerate(PdfReader(io.BytesIO(data)).pages, start=1):

        def visit(
            text: str,
            cm: list[float],
            tm: list[float],
            font_dict: Any,
            font_size: float,
            n: int = number,
        ) -> None:
            text = text.rstrip("\n")  # pypdf ends a line of text with a line feed
            if not text.strip():
                return
            scale = math.sqrt(abs(tm[0] * tm[3] - tm[1] * tm[2]))
            scale *= math.sqrt(abs(cm[0] * cm[3] - cm[1] * cm[2]))
            found.append(
                Run(
                    n,
                    text,
                    round(font_size * scale, 2),
                    tm[4] * cm[0] + tm[5] * cm[2] + cm[4],
                    tm[4] * cm[1] + tm[5] * cm[3] + cm[5],
                )
            )

        page.extract_text(visitor_text=visit)
    return found


def detail_ids(data: bytes, ids: set[str]) -> list[str]:
    """The ids printed in the id column of the detail pages, in reading order."""
    runs = runs_of(data)
    first = min(run.page for run in runs if run.text == "The detail")
    return [
        run.text
        for run in runs
        if run.page >= first and run.size == 9.0 and run.text in ids and run.x < MARGIN + 115
    ]


def assert_never_validated(text: str) -> None:
    """The word 'validated' appears only inside 'Not validated'."""
    for found in re.finditer(r"(?i)(not )?validated", text):
        assert found.group(1), (
            f"reads as validated: ...{text[max(0, found.start() - 40) : found.end()]}"
        )


# --- F5: the same nodes and counts as the screen and the .xlsx -------------------------------


def test_F5_the_pdf_holds_the_same_nodes_and_counts_as_the_screen_and_the_xlsx(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    rig.frame.confirm_baseline(initiative_id)
    view = rig.frame.state(initiative_id).map
    assert view is not None
    xlsx, _ = rig.frame.export_xlsx(initiative_id)
    data, _ = rig.frame.export_pdf(initiative_id)

    read = read_model(xlsx)
    ids = [node.id for node in read.nodes]
    assert len(ids) == 15
    assert detail_ids(data, set(ids)) == ids  # every id once, in the order of the .xlsx
    screen = counts_summary({int(level): n for level, n in view.counts.items()})
    assert screen == "1 top level, 2 groups, 4 capabilities, 8 sub-capabilities"
    assert f"Counts: {screen}" in page_texts(data)[0]
    assert read.counts == {int(level): n for level, n in view.counts.items()}
    assert f"End of the Capability Map. {len(ids)} items listed." in page_texts(data)[-1]


def test_F5_the_counts_line_is_the_screens_wording() -> None:
    assert counts_line({1: 1, 2: 5, 3: 15, 4: 33}) == (
        "1 top level, 5 groups, 15 capabilities, 33 sub-capabilities"
    )
    assert counts_line({1: 1, 2: 1, 3: 1, 4: 1}) == (
        "1 top level, 1 group, 1 capability, 1 sub-capability"
    )
    assert counts_line({1: 1, 2: 0, 3: 0, 4: 0}).startswith("1 top level, 0 groups")
    assert counts_line({1: 2, 2: 0, 3: 0, 4: 0}).startswith("2 top levels")
    wording = {1: 1, 2: 7, 3: 24, 4: 86}
    assert counts_line(wording) == counts_summary(wording)


def test_F5_every_node_once_in_tree_order_even_when_the_list_is_scrambled() -> None:
    scrambled = [
        ex("1.1.1", 3, "Deep", "1.1"),
        ex("1", 1, "Root", None),
        ex("1.2", 2, "Second", "1"),
        ex("1.1", 2, "First", "1"),
        ex("9.9.9", 3, "Orphan", "9.9"),
        ex("a", 2, "Loop a", "b"),
        ex("b", 2, "Loop b", "a"),
    ]
    data = make(scrambled)
    expected = [node.id for node in export_order(scrambled)]
    assert expected == ["1", "1.2", "1.1", "1.1.1", "9.9.9", "a", "b"]
    assert detail_ids(data, set(expected)) == expected


def test_F5_the_counts_given_must_equal_the_nodes_given() -> None:
    nodes = tree()
    with pytest.raises(PdfInputError, match="level 4"):
        build_pdf(nodes, about(), None, {1: 1, 2: 2, 3: 4, 4: 9})
    with pytest.raises(PdfInputError, match="level 1, 2, 3, 4"):
        build_pdf(nodes, about(), None, {})


def test_F5_a_blank_reason_and_a_blank_name_read_not_recorded_never_empty() -> None:
    nodes = [ex("1", 1, "Root", None, why="   "), ex("1.1", 2, "  \t ", "1", why=None)]
    data = make(nodes)
    text = page_texts(data)
    assert "Not recorded" in " ".join(text[1:])
    assert " ".join(text[1:]).count("Not recorded") >= 3  # reason, name, reason


def test_F5_an_empty_map_still_gives_a_valid_pdf_that_says_so() -> None:
    data = make([])
    text = " ".join(page_texts(data))
    assert data.startswith(b"%PDF-")
    assert "This map has no groups." in text and "This map has no items." in text
    assert "0 top levels, 0 groups, 0 capabilities, 0 sub-capabilities" in text


# --- F5: the four states and the first page --------------------------------------------------


@pytest.mark.parametrize(
    ("label", "changes", "must_say"),
    [
        (
            "hypothesis",
            {},
            [HYPOTHESIS, "Version: Not confirmed", "Where it came from: Live"],
        ),
        (
            "supplied",
            {"state": "Supplied", "mode_badge": "Not applicable", "source_file": "my model.xlsx"},
            [SUPPLIED, "Where it came from: Imported model: my model.xlsx"],
        ),
        (
            "baseline from a generated map",
            {
                "state": "Baseline",
                "version": "0.1",
                "frozen_on": "2026-11-20",
                "origin_note": "Hypothesis",
            },
            [f"State: Frozen on 2026-11-20. {HYPOTHESIS}", "Version: 0.1"],
        ),
        (
            "baseline from a supplied map",
            {
                "state": "Baseline",
                "version": "0.1",
                "frozen_on": "2026-11-20",
                "origin_note": "Supplied",
                "mode_badge": "Not applicable",
            },
            [f"State: Frozen on 2026-11-20. {SUPPLIED}"],
        ),
        (
            "draft from a baseline",
            {
                "state": "Draft",
                "version": "0.2",
                "baseline_version": "0.1",
                "origin_note": "Hypothesis",
            },
            [
                f"State: Draft. Version 0.1 is the frozen baseline. {HYPOTHESIS}",
                "Version: 0.2",
            ],
        ),
        (
            "baseline whose freeze date was not kept",
            {"state": "Baseline", "version": "0.1", "origin_note": "Supplied"},
            [f"State: Frozen on: Not recorded. {SUPPLIED}"],
        ),
        (
            "baseline with no origin recorded",
            {"state": "Baseline", "version": "0.1", "frozen_on": "2026-11-20"},
            ["State: Frozen on 2026-11-20. Not validated."],
        ),
    ],
)
def test_F5_the_first_page_shows_the_state_and_version_and_never_reads_as_validated(
    label: str, changes: dict[str, Any], must_say: list[str]
) -> None:
    state = changes.get("state", "Hypothesis")
    data = make(about_=about(state, **{k: v for k, v in changes.items() if k != "state"}))
    first = page_texts(data)[0]
    for phrase in must_say:
        assert phrase in first, f"{label}: {phrase!r} not on page 1"
    assert "Made on 2026-11-21" in first
    # UIR-05: the version is said once, in the title block, and not again in a state box
    assert "Baseline version" not in first
    for text in page_texts(data):
        assert_never_validated(text)


def test_F5_UIR05_page_one_has_no_bordered_state_box_the_state_is_a_line_of_the_facts() -> None:
    from pypdf.generic import ContentStream

    reader = PdfReader(io.BytesIO(make()))
    stream = ContentStream(reader.pages[0].get_contents(), reader)
    widths = [float(operands[0]) for operands, op in stream.operations if op == b"w"]
    assert 1.5 not in widths  # the heavy border of the old state band is gone
    # and no box of any weight is drawn round the state: page 1 has no rectangle, and only the four
    # hairlines of the header, the footer and the table rules are stroked
    operators = [op for _operands, op in stream.operations]
    assert b"re" not in operators
    assert operators.count(b"S") <= 4
    assert "State: " in page_texts(make())[0]


def test_F5_a_framework_line_appears_only_when_given() -> None:
    line = "Structured using A public framework: general knowledge, verify externally."
    assert f"Framework: {line}" in page_texts(make(framework=line))[0]
    other = "No recognised framework used."
    assert f"Framework: {other}" in page_texts(make(framework=other))[0]
    assert "Framework:" not in page_texts(make())[0]


def test_F5_each_state_through_the_service_says_what_the_screen_says(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    generated = rig.generated()
    first = page_texts(rig.frame.export_pdf(generated)[0])[0]
    assert HYPOTHESIS in first and "Version: Not confirmed" in first
    assert (
        "Framework: Structured using A public framework: general knowledge, verify externally."
        in first
    )

    rig.frame.confirm_baseline(generated)
    first = page_texts(rig.frame.export_pdf(generated)[0])[0]
    assert f"State: Frozen on 2026-11-21. {HYPOTHESIS}" in first

    rig.frame.new_version(generated)
    data, name = rig.frame.export_pdf(generated)
    first = page_texts(data)[0]
    assert f"State: Draft. Version 0.1 is the frozen baseline. {HYPOTHESIS}" in first
    assert name == "capability-map-equipment-loans-v0.2.pdf"

    imported = rig.frame.create_initiative("import", "Imported", "Insurance", FrameInputs())
    rig.frame.import_model(imported.id, "Imported", "Insurance", "my model.xlsx", build_template())
    first = page_texts(rig.frame.export_pdf(imported.id)[0])[0]
    assert SUPPLIED in first and "Imported model: my model.xlsx" in first
    assert "Framework:" not in first and "Live" not in first


def test_F5_the_xlsx_of_a_draft_says_draft_and_the_pdf_says_the_same_version_words(
    tmp_path: Path,
) -> None:
    from openpyxl import load_workbook  # type: ignore[import-untyped]

    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    rig.frame.confirm_baseline(initiative_id)
    rig.frame.new_version(initiative_id)
    xlsx, xlsx_name = rig.frame.export_xlsx(initiative_id)
    rows = [[c.value for c in row] for row in load_workbook(io.BytesIO(xlsx))["About"].iter_rows()]
    assert ["State", "Draft"] in rows and ["Version", "0.2"] in rows
    assert ["Frozen baseline", "Version 0.1"] in rows
    _, pdf_name = rig.frame.export_pdf(initiative_id)
    assert xlsx_name.removesuffix(".xlsx") == pdf_name.removesuffix(".pdf")


def test_F5_a_download_before_there_is_a_map_is_refused(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    with pytest.raises(NoSuchMap):
        rig.frame.export_pdf(rig.new_initiative())


# --- S-F3: badges and the confidential marking -----------------------------------------------


def test_S_F3_the_badge_words_are_the_screens() -> None:
    live = page_texts(make(about_=about(mode_badge="Live")))[0]
    reference = page_texts(make(about_=about("Supplied", mode_badge="Reference run")))[0]
    assert "Where it came from: Live" in live and "Reference run" not in live
    assert "Where it came from: Reference run" in reference and "Live" not in reference


def test_S_F3_the_reference_map_carries_the_marking_in_the_header_and_the_footer_of_every_page(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.new_initiative("SWIFT PTW")
    rig.make_reference(initiative_id, raw_reference_nodes())
    data, _ = rig.frame.export_pdf(initiative_id)
    assert "Where it came from: Reference run" in page_texts(data)[0]
    assert_marking_on_every_page(data, pages_expected=None)


def assert_marking_on_every_page(data: bytes, pages_expected: int | None) -> None:
    runs = runs_of(data)
    pages = {run.page for run in runs}
    if pages_expected is not None:
        assert len(pages) == pages_expected
    for page in pages:
        marks = [r for r in runs if r.page == page and r.text == CONFIDENTIAL_MARKING]
        assert any(r.y > PAGE_HEIGHT / 2 for r in marks), f"page {page}: no marking in the header"
        assert any(r.y < PAGE_HEIGHT / 2 for r in marks), f"page {page}: no marking in the footer"
    for text in page_texts(data):
        assert text.count(CONFIDENTIAL_MARKING) >= 2


def test_S_F3_the_marking_is_on_every_page_of_a_long_reference_map_and_on_none_of_another(
    kitchen_sink: bytes,
) -> None:
    pages = len(PdfReader(io.BytesIO(kitchen_sink)).pages)
    assert pages >= 5
    assert_marking_on_every_page(kitchen_sink, pages_expected=pages)
    plain = make(tree(5, 4, 5))
    for text in page_texts(plain):
        assert "BASF" not in text and "confidential" not in text.lower()


# --- S-F8: one look --------------------------------------------------------------------------


@pytest.fixture(scope="module")
def kitchen_sink() -> bytes:
    """About 130 nodes on several pages, confidential, a long name, a CJK name, a framework."""
    nodes = tree(5, 4, 5)
    for index, name in (
        (3, "W" * 120),
        (4, ("Mix of words " * 10)[:120]),
        (5, "Name \u6f22\u5b57 here"),
    ):
        nodes[index] = ex(nodes[index].id, 4, name, nodes[index].parent_id)
    info = about(
        "Supplied", mode_badge="Reference run", confidential=True, version="0.1", initiative="Ref"
    )
    return make(nodes, info, "No recognised framework used.")


def test_S_F8_no_text_is_smaller_than_9_pt_and_every_size_is_one_the_brief_names(
    kitchen_sink: bytes,
) -> None:
    sizes = [run.size for run in runs_of(kitchen_sink)]
    assert sizes
    assert min(sizes) >= 9.0 - 0.01
    assert min(sizes) == 9.0  # ids and the footer are exactly 9 pt
    assert set(sizes) <= ALLOWED_SIZES


def test_S_F8_nothing_is_printed_inside_the_15_mm_margins(kitchen_sink: bytes) -> None:
    for run in runs_of(kitchen_sink):
        assert run.x >= MARGIN - 0.5, run
        assert run.y >= MARGIN - 0.5, run
        assert run.y <= PAGE_HEIGHT - MARGIN + 0.5, run


def test_S_F8_the_page_is_a4_landscape(kitchen_sink: bytes) -> None:
    for page in PdfReader(io.BytesIO(kitchen_sink)).pages:
        assert abs(float(page.mediabox.width) - 841.89) < 0.1
        assert abs(float(page.mediabox.height) - 595.28) < 0.1


def test_S_F8_one_font_family_is_embedded_and_no_standard_font_is_used(kitchen_sink: bytes) -> None:
    names: set[str] = set()
    for page in PdfReader(io.BytesIO(kitchen_sink)).pages:
        resources: Any = page["/Resources"]
        fonts: Any = resources.get("/Font", {})
        for reference in fonts.values():
            font = reference.get_object()
            if "/DescendantFonts" in font:
                font = font["/DescendantFonts"][0].get_object()
            base = str(font["/BaseFont"])
            names.add(base.split("+")[-1])
            descriptor = font["/FontDescriptor"].get_object()
            assert any(key in descriptor for key in ("/FontFile", "/FontFile2", "/FontFile3")), base
    assert names == {"DejaVuSans", "DejaVuSans-Bold"}


def test_S_F8_the_bundled_font_is_the_original_with_its_licence_and_its_source_recorded() -> None:
    notice = (FONT_DIR / "NOTICE.txt").read_text(encoding="utf-8")
    for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "LICENSE_DEJAVU.txt"):
        digest = hashlib.sha256((FONT_DIR / name).read_bytes()).hexdigest()
        assert f"{digest}  {name}" in notice, f"{name} is not the file the notice records"
    licence = (FONT_DIR / "LICENSE_DEJAVU.txt").read_text(encoding="utf-8")
    assert "Permission is hereby granted, free of charge" in licence
    assert "matplotlib" in notice and "nothing is fetched at run time" in notice.replace("\n", " ")


# --- F5: several pages, Page n of N ----------------------------------------------------------


def test_F5_page_n_of_n_is_right_on_every_page_of_a_long_map(kitchen_sink: bytes) -> None:
    texts = page_texts(kitchen_sink)
    total = len(texts)
    assert total >= 5
    for number, text in enumerate(texts, start=1):
        assert f"Page {number} of {total}" in text
        assert f"Page {number} of {total + 1}" not in text
    assert "Page 1 of 1" not in texts[0]


def test_F5_the_header_and_the_footer_are_on_every_page_with_the_state_version_and_date(
    kitchen_sink: bytes,
) -> None:
    for text in page_texts(kitchen_sink):
        assert "Blueprint Studio \u00b7 Capability Map \u00b7 Ref" in text
        assert "Version: 0.1 \u00b7 Supplied \u00b7 2026-11-21" in text


def test_F5_a_small_map_is_the_overview_then_the_detail_and_no_empty_page() -> None:
    texts = page_texts(make(tree(1, 1, 1)))
    assert len(texts) == 2
    assert "Page 1 of 2" in texts[0] and "Page 2 of 2" in texts[1]
    assert "The detail" in texts[1] and "The detail" not in texts[0]


def _realistic_map() -> list[ExportNode]:
    """1 top level, 7 groups, 24 capabilities, 86 sub-capabilities; names of ordinary length."""
    per_group = [4, 3, 3, 4, 4, 3, 3]
    nodes = [ex("1", 1, "Permit to work", None, None)]
    subs_left = 86
    capabilities = sum(per_group)
    done = 0
    for g, count in enumerate(per_group, start=1):
        nodes.append(ex(f"1.{g}", 2, f"Group {g} of the work", "1"))
        for c in range(1, count + 1):
            nodes.append(ex(f"1.{g}.{c}", 3, f"Check and sign off {g} {c}", f"1.{g}"))
            amount = subs_left // (capabilities - done)
            subs_left -= amount
            done += 1
            for s in range(1, amount + 1):
                nodes.append(ex(f"1.{g}.{c}.{s}", 4, f"Sub item {g} {c} {s}", f"1.{g}.{c}"))
    return nodes


def test_F5_the_map_on_a_page_shows_every_group_and_capability_on_page_1() -> None:
    nodes = _realistic_map()
    assert counts_of(nodes) == {1: 1, 2: 7, 3: 24, 4: 86}
    data = make(nodes)
    runs = runs_of(data)
    first_detail = min(run.page for run in runs if run.text == "The detail")
    assert first_detail == 2  # the overview did not spill onto a second page
    first = [run.text.strip() for run in runs if run.page == 1]
    for node in nodes:
        if node.level in (2, 3):
            # a group's heading is its id and its name in one line; a capability's id stands alone
            assert any(text == node.id or text.startswith(f"{node.id} ") for text in first), node.id
    # the number of level 4 items sits beside each capability: a digit on the same line, in the
    # same column
    column = 85 * 72 / 25.4
    for node in nodes:
        if node.level != 3:
            continue
        label = next(r for r in runs if r.page == 1 and r.text == node.id and r.size == 9.0)
        beside = [
            r
            for r in runs
            if r.page == 1
            and r.text.isdigit()
            and abs(r.y - label.y) < 0.5
            and label.x < r.x <= label.x + column
        ]
        below = sum(1 for other in nodes if other.parent_id == node.id)
        assert [int(r.text) for r in beside] == [below], node.id
    assert (
        "Counts: 1 top level, 7 groups, 24 capabilities, 86 sub-capabilities" in page_texts(data)[0]
    )


def test_F5_a_map_with_many_groups_continues_the_overview_and_loses_nothing() -> None:
    nodes = tree(40, 3, 1)
    data = make(nodes)
    runs = runs_of(data)
    first_detail = min(run.page for run in runs if run.text == "The detail")
    assert first_detail >= 3  # the overview needed more than one page
    before = " ".join(
        flat(PdfReader(io.BytesIO(data)).pages[i].extract_text()) for i in range(first_detail - 1)
    )
    for node in nodes:
        if node.level in (2, 3):
            assert re.search(rf"(?<![\w.]){re.escape(node.id)}(?![\w.])", before), node.id
    for page in range(first_detail):
        assert any(r.page == page + 1 and 100 < r.y < 480 for r in runs), f"page {page + 1} empty"


def test_F5_a_group_taller_than_a_column_is_split_with_its_heading_repeated() -> None:
    nodes = [ex("1", 1, "Root", None), ex("1.1", 2, "The very large group", "1")]
    nodes += [ex(f"1.1.{c}", 3, f"Capability number {c}", "1.1") for c in range(1, 61)]
    data = make(nodes)
    text = " ".join(page_texts(data))
    for c in range(1, 61):
        assert f"Capability number {c} " in text + " "
    assert text.count("1.1 The very large group") >= 2  # repeated where the group continues


# --- Long names, other alphabets, characters the font lacks ----------------------------------


@pytest.mark.parametrize(
    "name",
    [
        "W" * 120,
        "n" * 120,
        "A long name with plenty of ordinary words that goes on and on and on, " + "x" * 50,
        ("Lorem ipsum dolor sit amet " * 6)[:120],
    ],
    ids=["widest-letter-no-spaces", "narrow-letter-no-spaces", "words", "repeated-words"],
)
def test_S_F8_a_name_of_120_characters_is_complete_wherever_it_is_printed(name: str) -> None:
    assert len(name) == 120
    nodes = tree(1, 1, 1)
    nodes[1] = ex("1.1", 2, name, "1")
    nodes[2] = ex("1.1.1", 3, name, "1.1")
    nodes[3] = ex("1.1.1.1", 4, name, "1.1.1")
    squeezed = "".join(" ".join(page_texts(make(nodes))).split())
    # a group and a capability appear in the overview and in the detail; a sub-capability in the
    # detail only
    assert squeezed.count("".join(name.split())) == 5


def test_S_F8_greek_and_cyrillic_and_accented_names_read_back_exactly() -> None:
    # Accented Latin, Greek ("Greek names") and Cyrillic ("Cyrillic and digits").
    names = [
        "\u00dcberpr\u00fcfung der Anlage",
        "\u0395\u03bb\u03bb\u03b7\u03bd\u03b9\u03ba\u03ac "
        "\u03bf\u03bd\u03cc\u03bc\u03b1\u03c4\u03b1",
        "\u041a\u0438\u0440\u0438\u043b\u043b\u0438\u0446\u0430 "
        "\u0438 \u0446\u0438\u0444\u0440\u044b",
    ]
    nodes = tree(1, 1, 1)
    nodes += [ex(f"1.1.1.{n}", 4, name, "1.1.1") for n, name in enumerate(names, start=2)]
    text = " ".join(page_texts(make(nodes)))
    for name in names:
        assert name in text
    assert PLACEHOLDER not in text
    assert "not in the PDF" not in text  # no notice when nothing was replaced


def test_S_F8_a_character_the_font_lacks_gets_a_visible_placeholder_and_a_notice() -> None:
    cjk = "Name \u6f22\u5b57 and \u8cc7\u6750"
    thai = "\u0e01"
    nodes = tree(1, 1, 1)
    nodes[3] = ex("1.1.1.1", 4, cjk, "1.1.1", why=f"Reason {thai}")
    texts = page_texts(make(nodes))
    everything = " ".join(texts)
    assert "Name \ufffd\ufffd and \ufffd\ufffd" in everything
    for lost in ("\u6f22", "\u5b57", "\u8cc7", "\u6750", thai):
        assert lost not in everything
    assert "Reason \ufffd" in everything
    assert (
        f"Characters not shown: 5 characters in this map cannot be drawn in this PDF and appear as "
        f"{PLACEHOLDER}. The Excel download has the full text." in texts[0]
    )


def test_S_F8_a_character_the_font_lacks_in_the_initiative_name_is_marked_in_the_header_too() -> (
    None
):
    texts = page_texts(make(about_=about(initiative="Plant \u6f22")))
    assert all("Plant \ufffd" in text for text in texts)
    assert (
        "Characters not shown: 1 character in this map cannot be drawn in this PDF and appears as "
        f"{PLACEHOLDER}." in texts[0]
    )


def test_S_F8_a_lone_surrogate_in_a_name_or_an_id_is_replaced_and_does_not_stop_the_build() -> None:
    lone = chr(0xD800)
    nodes = tree(1, 1, 1)
    nodes[1] = ex(f"1.1{lone}", 2, f"Group{lone}", "1")
    nodes[2] = ex("1.1.1", 3, "Capability", f"1.1{lone}")
    data = make(nodes)
    text = " ".join(page_texts(data))
    assert f"Group{PLACEHOLDER}" in text and f"1.1{PLACEHOLDER}" in text
    assert "Characters not shown: 2 characters" in page_texts(data)[0]  # the id and the name


def test_S_F8_control_characters_are_removed_and_whitespace_is_one_space() -> None:
    nodes = tree(1, 1, 1)
    nodes[3] = ex("1.1.1.1", 4, "A\x00B\x07C\tD\nE   F\u00a0G", "1.1.1")
    text = " ".join(page_texts(make(nodes)))
    assert "ABC D E F G" in text
    assert PLACEHOLDER not in text


# --- A2: planted faults ----------------------------------------------------------------------

PLANTED = [
    "<b>x</b>",
    "&amp;",
    "<para>",
    "=1+1",
    "<font size=1>tiny</font>",
    "<br/>lines<br/>",
    "<a href='http://example.invalid/x'>link</a>",
    "<img src='file:///c:/windows/win.ini'/>",
    "&#65; &lt;i&gt; &",
    "</para></b></font>",
    "<seq id='x'/> <onDraw name='x'/>",
    "]]> <![CDATA[ x ]]>",
]


def test_A2_text_that_looks_like_markup_is_printed_as_it_is_and_changes_nothing() -> None:
    nodes = tree(1, 1, 1)
    for index, planted in enumerate(PLANTED, start=1):
        nodes.append(ex(f"1.1.1.{index + 1}", 4, planted, "1.1.1", why=planted))
    info = about(
        initiative="<b>Initiative</b> & <para>",
        version="<b>0.1</b>",
        source_file="<i>file</i>.xlsx",
        mode_badge="Not applicable",
    )
    data = make(nodes, info, "Structured using <b>X</b>: general knowledge, verify externally.")
    text = " ".join(page_texts(data))
    for planted in PLANTED:
        assert flat(planted) in text, planted
    assert "<b>Initiative</b> & <para>" in text
    assert "Structured using <b>X</b>: general knowledge, verify externally." in text
    assert "Imported model: <i>file</i>.xlsx" in text
    assert "Version: <b>0.1</b>" in text
    # the markup did not become a link, an image or a smaller font
    for page in PdfReader(io.BytesIO(data)).pages:
        assert "/Annots" not in page
    assert min(run.size for run in runs_of(data)) == 9.0
    detail = detail_ids(data, {n.id for n in nodes})
    assert detail == [n.id for n in export_order(nodes)]


def test_A2_the_download_makes_no_network_call(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a network call was attempted")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
    nodes = tree()
    nodes[3] = ex("1.1.1.1", 4, "<img src='http://example.invalid/a.png'/>", "1.1.1")
    assert make(nodes).startswith(b"%PDF-")


# --- F5: the same map gives the same bytes ---------------------------------------------------


def _document_id(data: bytes) -> list[str]:
    identifiers: Any = PdfReader(io.BytesIO(data)).trailer["/ID"]
    return [repr(part) for part in identifiers]


def test_F5_two_builds_of_the_same_map_are_the_same_bytes_with_a_fixed_date_and_id() -> None:
    first, second = make(tree(3, 3, 3)), make(tree(3, 3, 3))
    assert first == second
    metadata = PdfReader(io.BytesIO(first)).metadata
    assert metadata is not None
    assert str(metadata["/CreationDate"]) == "D:20000101000000+00'00'"
    assert str(metadata["/ModDate"]) == "D:20000101000000+00'00'"
    assert _document_id(first) == _document_id(second)
    other = make(tree(3, 3, 2))
    assert other != first and _document_id(other) != _document_id(first)


def test_F5_a_different_date_or_state_is_a_different_file() -> None:
    base = make()
    assert make(about_=about(generated_on="2026-11-22")) != base
    assert make(about_=about("Supplied")) != base


def test_F5_without_the_invariant_flag_two_builds_would_differ() -> None:
    """The premise of the determinism test: ReportLab stamps the clock and a fresh id unless told
    not to. A plain canvas shows it cheaply."""

    def render(**flags: Any) -> bytes:
        buffer = io.BytesIO()
        page = canvas.Canvas(buffer, **flags)
        page.drawString(50, 50, "same text")
        page.save()
        return buffer.getvalue()

    with pytest.MonkeyPatch.context() as patch:
        patch.delenv("SOURCE_DATE_EPOCH", raising=False)
        assert render(invariant=1) == render(invariant=1)
        assert render(invariant=0) != render(invariant=0)


def test_F5_the_bytes_do_not_depend_on_the_process_or_its_hash_seed() -> None:
    # The child imports only the PDF builder and receives the map as JSON on stdin.
    code = """
import hashlib, json, sys
from frame.pdf import build_pdf
from frame.workbook import ExportAbout, ExportNode
given = json.load(sys.stdin)
nodes = [ExportNode(**n) for n in given['nodes']]
counts = {int(k): v for k, v in given['counts'].items()}
data = build_pdf(nodes, ExportAbout(**given['about']), None, counts)
print(hashlib.sha256(data).hexdigest())
"""
    nodes = tree(3, 3, 3)
    given = json.dumps(
        {
            "nodes": [asdict(node) for node in nodes],
            "about": asdict(about()),
            "counts": counts_of(nodes),
        }
    )

    def digest(seed: str) -> str:
        env = {k: v for k, v in os.environ.items() if k != "SOURCE_DATE_EPOCH"}
        env.update(PYTHONHASHSEED=seed, PYTHONPATH=str(BACKEND))
        done = subprocess.run(
            [sys.executable, "-c", code],
            input=given,
            env=env,
            capture_output=True,
            text=True,
            check=True,
            cwd=ROOT,
        )
        return done.stdout.strip()

    here = hashlib.sha256(make(nodes)).hexdigest()
    assert digest("1") == digest("2") == here


# --- FRM-21: the download and its route ------------------------------------------------------


def test_F5_FRM21_the_service_names_the_file_like_the_xlsx_and_builds_it_from_the_stored_map(
    tmp_path: Path,
) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    data, name = rig.frame.export_pdf(initiative_id)
    assert name == "capability-map-equipment-loans-vunconfirmed.pdf"
    assert data.startswith(b"%PDF-")
    rig.frame.confirm_baseline(initiative_id)
    again, name = rig.frame.export_pdf(initiative_id)
    assert name == "capability-map-equipment-loans-v0.1.pdf"
    assert again == rig.frame.export_pdf(initiative_id)[0]  # same map, same bytes
    assert name == rig.frame.export_xlsx(initiative_id)[1].replace(".xlsx", ".pdf")


def _client(rig: FrameRig, tmp_path: Path) -> TestClient:
    settings = make_settings(
        data_dir=rig.data_dir,
        demo_data_dir=tmp_path / "no-demo",
        prompt_dir=PROMPT_DIR,
        live_ai_enabled=True,
        live_ai_on_reference_data=True,
    )
    return loopback_client(
        create_app(settings, load_reference=False, gateway=FakeGateway(result(reply())))
    )


def test_F5_FRM21_the_route_returns_a_pdf_attachment_and_writes_nothing(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    initiative_id = rig.generated()
    rig.frame.confirm_baseline(initiative_id)
    client = _client(rig, tmp_path)

    def snapshot() -> dict[str, bytes]:
        return {str(p): p.read_bytes() for p in sorted(rig.data_dir.rglob("*")) if p.is_file()}

    before = snapshot()
    response = client.get(f"/api/initiatives/{initiative_id}/frame/export.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == (
        'attachment; filename="capability-map-equipment-loans-v0.1.pdf"'
    )
    assert response.content.startswith(b"%PDF-")
    first = flat(PdfReader(io.BytesIO(response.content)).pages[0].extract_text())
    assert "Version: 0.1" in first and "2 groups, 4 capabilities, 8 sub-capabilities" in first
    assert "Baseline version 0.1" not in first  # UIR-05: no box that repeats the version
    assert snapshot() == before  # a GET builds the file from the stored map and keeps nothing


def test_F5_FRM21_the_route_says_404_for_no_initiative_and_for_no_map(tmp_path: Path) -> None:
    rig = FrameRig(tmp_path)
    client = _client(rig, tmp_path)
    missing = client.get("/api/initiatives/ini-0000ffff/frame/export.pdf")
    assert missing.status_code == 404
    no_map = client.get(f"/api/initiatives/{rig.new_initiative()}/frame/export.pdf")
    assert no_map.status_code == 404
    assert "%PDF" not in no_map.text


def test_F5_FRM21_a_name_in_a_script_that_needs_shaping_is_replaced_and_counted() -> None:
    from frame.pdf import _supported_characters, _Text

    text = _Text(_supported_characters())
    shown = text.clean("Latin, Ελληνικά, кириллица, שלום, مرحبا")
    assert shown.startswith("Latin, Ελληνικά, кириллица, ")
    assert text.replaced == 9  # four Hebrew and five Arabic letters


def test_FND18_the_pdf_colours_are_the_navy_and_panel_border_tokens() -> None:
    import json

    from frame import pdf

    tokens = json.loads(
        (Path(__file__).resolve().parents[2] / "frontend/src/ui/tokens/tokens.json").read_text(
            encoding="utf-8"
        )
    )["color"]
    assert pdf._NAVY.hexval().upper().endswith(tokens["navy"]["value"].lstrip("#").upper())  # noqa: SLF001
    assert (
        pdf._HAIRLINE.hexval()
        .upper()
        .endswith(  # noqa: SLF001
            tokens["border-panel"]["value"].lstrip("#").upper()
        )
    )
