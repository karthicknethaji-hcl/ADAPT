"""Stories: L2 and L3 (DLV-09, spec 09 section 4.1, M9). Downloads are built by code from stored
data: the same download twice on unchanged data gives the same content. This is stronger than
the brief asks (it asks to leave out the cover date, the file name date and the archive
timestamps): nothing in a download comes from the clock, so the bytes are equal even when two
seconds (the resolution of a zip timestamp) pass between two downloads. The tension with spec 07
section 5.4, which names a date on the cover and in the file name, is in the M9 spec-drift change
request: the cover carries the RECORDED date of the version, or Not recorded, never the day of the
download. Synthetic data only."""

import io
import time
import zipfile
from pathlib import Path

import pytest

from tests.backend.design_support import DesignRig
from tests.backend.test_deliverables import _made


@pytest.fixture
def made(tmp_path: Path) -> DesignRig:
    return _made(tmp_path)


def _archive(rig: DesignRig) -> bytes:
    response = rig.client.get(f"/api/initiatives/{rig.id}/deliverables/download-all")
    assert response.status_code == 200, response.text
    return bytes(response.content)


def test_DLV09_download_all_twice_on_unchanged_data_is_the_same_archive_byte_for_byte(
    made: DesignRig,
) -> None:
    first = _archive(made)
    time.sleep(2.1)  # past the 2 s resolution of a zip timestamp, and past a day's clock tick
    second = _archive(made)
    assert first == second
    members = zipfile.ZipFile(io.BytesIO(first)).namelist()
    assert "MANIFEST.csv" in members and len(members) >= 2


def test_DLV09_every_file_of_the_archive_has_the_same_content_and_timestamp_both_times(
    made: DesignRig,
) -> None:
    first = zipfile.ZipFile(io.BytesIO(_archive(made)))
    second = zipfile.ZipFile(io.BytesIO(_archive(made)))
    assert first.namelist() == second.namelist()
    for name in first.namelist():
        assert first.read(name) == second.read(name), name
        assert first.getinfo(name).date_time == second.getinfo(name).date_time, name


def test_DLV09_each_single_download_is_the_same_twice_in_every_format_offered(
    made: DesignRig,
) -> None:
    rows = made.client.get(f"/api/initiatives/{made.id}/deliverables").json()["rows"]
    checked = 0
    for row in rows:
        if not row["ready"]:
            continue
        for fmt in row["formats"]:
            url = f"/api/initiatives/{made.id}/deliverables/{row['key']}/download"
            one = made.client.get(url, params={"format": fmt["id"]})
            two = made.client.get(url, params={"format": fmt["id"]})
            assert one.status_code == two.status_code == 200, (row["key"], fmt["id"])
            assert one.content == two.content, (row["key"], fmt["id"])
            checked += 1
    assert checked >= 3  # it compared real files, not nothing


def test_DLV09_a_change_to_the_stored_data_changes_the_download(made: DesignRig) -> None:
    before = _archive(made)
    made.add_requirements(count=3)  # more requirements are stored
    assert _archive(made) != before
