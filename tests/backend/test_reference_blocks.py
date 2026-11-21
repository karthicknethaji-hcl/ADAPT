"""Tests for reading the v0.8 file (spec 10 REF-02, REF-03; story R1). Synthetic file only."""

import hashlib
from pathlib import Path

import pytest

from loaders.errors import ReferenceFileChanged, ReferenceFileMissing, ReferenceFileUnreadable
from loaders.reference_blocks import BLOCK_IDS, check_file, parse_blocks, read_blocks
from loaders.reference_manifest import Manifest
from tests.backend.reference_fixture import render_html, synthetic_blocks, write_demo_folder

LOADERS = Path(__file__).resolve().parents[2] / "backend" / "loaders"


def _manifest_for(raw: bytes) -> Manifest:
    return Manifest(
        file_name="synthetic_explorer.html",
        file_sha256=hashlib.sha256(raw).hexdigest(),
        file_size_bytes=len(raw),
    )


def test_R1_a_missing_file_is_named_with_where_to_place_it(tmp_path: Path) -> None:
    manifest = Manifest(file_name="synthetic_explorer.html")
    with pytest.raises(ReferenceFileMissing) as caught:
        check_file(tmp_path / "synthetic_explorer.html", manifest)
    assert "synthetic_explorer.html" in caught.value.message
    assert "Place" in caught.value.message and "restart" in caught.value.message


def test_REF02_a_file_that_is_not_the_recorded_one_stops_the_load_and_names_both_values(
    tmp_path: Path,
) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    path = folder / manifest.file_name
    path.write_bytes(path.read_bytes() + b" ")  # one byte different
    with pytest.raises(ReferenceFileChanged) as caught:
        check_file(path, manifest)
    message = caught.value.message
    assert manifest.file_sha256 in message  # the recorded value
    assert hashlib.sha256(path.read_bytes()).hexdigest() in message  # the value found
    assert str(manifest.file_size_bytes) in message and str(manifest.file_size_bytes + 1) in message


def test_REF02_the_same_bytes_pass_and_give_the_five_blocks(tmp_path: Path) -> None:
    folder, manifest = write_demo_folder(tmp_path / "demo")
    blocks = read_blocks(folder / manifest.file_name, manifest)
    assert set(blocks.reg) >= {"sources", "cw_steps"}
    assert len(blocks.cm["units"]) == 4  # type: ignore[arg-type]
    assert set(blocks.slides) == {"1", "2"} and set(blocks.rmslides) == {"3"}


def test_REF03_a_script_with_a_wanted_id_that_is_not_json_data_is_ignored_not_run(
    tmp_path: Path,
) -> None:
    # The fixture puts a JavaScript element with id="reg" before the real data block. Reading must
    # take the data block and must not choke on, parse, or run the other.
    html = render_html(synthetic_blocks())
    assert 'type="text/javascript" id="reg"' in html
    raw = html.encode("utf-8")
    blocks = parse_blocks(raw, _manifest_for(raw))
    assert "sources" in blocks.reg


@pytest.mark.parametrize("block", BLOCK_IDS)
def test_REF03_a_missing_block_is_named_and_nothing_is_loaded(block: str) -> None:
    data = synthetic_blocks()
    del data[block]
    raw = render_html(data).encode("utf-8")
    with pytest.raises(ReferenceFileUnreadable) as caught:
        parse_blocks(raw, _manifest_for(raw))
    assert f"'{block}'" in caught.value.message and "missing" in caught.value.message


def test_REF03_a_block_that_is_not_valid_json_is_named_and_its_content_is_not_repeated() -> None:
    html = render_html(synthetic_blocks()).replace(
        '<script id="cm" type="application/json">{',
        '<script id="cm" type="application/json">{ SECRETWORD',
    )
    raw = html.encode("utf-8")
    with pytest.raises(ReferenceFileUnreadable) as caught:
        parse_blocks(raw, _manifest_for(raw))
    assert "'cm'" in caught.value.message and "not valid JSON" in caught.value.message
    assert "SECRETWORD" not in caught.value.message


def test_REF03_a_block_that_appears_twice_is_refused() -> None:
    html = render_html(synthetic_blocks())
    block = '<script id="slides" type="application/json">{}</script>'
    raw = html.replace("</body>", block + "</body>").encode("utf-8")
    with pytest.raises(ReferenceFileUnreadable, match="appears 2 times"):
        parse_blocks(raw, _manifest_for(raw))


def test_REF03_a_block_that_is_not_an_object_is_refused() -> None:
    data: dict[str, object] = dict(synthetic_blocks())
    data["rmslides"] = []  # valid JSON, but not an object
    raw = render_html(data).encode("utf-8")  # type: ignore[arg-type]
    with pytest.raises(ReferenceFileUnreadable, match="not an object"):
        parse_blocks(raw, _manifest_for(raw))


def test_REF03_a_non_finite_number_is_refused() -> None:
    html = render_html(synthetic_blocks()).replace('"n": 1', '"n": NaN', 1)
    raw = html.encode("utf-8")
    with pytest.raises(ReferenceFileUnreadable, match="JSON does not allow"):
        parse_blocks(raw, _manifest_for(raw))


def test_REF03_a_file_that_is_not_utf8_is_refused() -> None:
    raw = render_html(synthetic_blocks()).encode("utf-8") + b"\xff\xfe"
    with pytest.raises(ReferenceFileUnreadable, match="not UTF-8"):
        parse_blocks(raw, _manifest_for(raw))


def test_REF03_no_loader_code_runs_text_from_the_file() -> None:
    # The loader reads data. It must contain no way to run what it read.
    for path in sorted(LOADERS.glob("*.py")):
        source = path.read_text(encoding="utf-8")
        for forbidden in (
            "eval(",
            "exec(",
            "compile(",
            "__import__(",
            "pickle",
            "subprocess",
            "os.system",
        ):
            assert forbidden not in source, f"{path.name} uses {forbidden}"
