"""Stories: D1 (add files, source ids, roles, coverage counts: DIS-02 to 05), S-F6 (a write that
fails leaves nothing half done: FND-14, FND-15) and A6 (a planted instruction in a page is data).
Every file is synthetic."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from pydantic import JsonValue

from discover import pdf_pages
from discover.errors import NoSuchSource, RoleRefused, SourceRefused
from discover.ingest import DiscoverIngest, coverage_of, display_name, stored_name
from discover.models import PageRecord
from repository.errors import RecordUnreadable, WriteFailed
from repository.json_store import JsonFileRepository
from tests.backend.helpers import sequential_ids, ticking_clock
from tests.backend.test_discover_guard import FIXTURES
from tests.backend.test_discover_pages import encrypted_pdf, fixture_bytes, make_pdf

S1_PDF = "synthetic_s1_equipment_loan_procedure.pdf"
S2_PDF = "synthetic_s2_equipment_loan_quick_guide.pdf"
S3_PDF = "synthetic_s3_loan_tool_manual.pdf"
MIXED_PDF = "synthetic_mixed_pages.pdf"
INJECTION_PDF = "synthetic_injection_page.pdf"


class Rig:
    def __init__(self, tmp_path: Path) -> None:
        self.data_dir = tmp_path / "data"
        self.repository = JsonFileRepository(
            self.data_dir, clock=ticking_clock(), new_id=sequential_ids()
        )
        self.initiative_id = self.repository.create_initiative("Synthetic loans").id
        self.ingest = DiscoverIngest(
            self.repository,
            clock=ticking_clock(),
            allow_list_path=FIXTURES / "synthetic_sources.json",
        )

    def add(self, name: str, data: bytes | None = None) -> str:
        record = self.ingest.add_source(
            self.initiative_id, name, fixture_bytes(name) if data is None else data
        )
        return record.id

    def folder(self) -> Path:
        return self.data_dir / "initiatives" / self.initiative_id

    def uploads(self) -> list[str]:
        return self.repository.list_uploads(self.initiative_id)

    def read(self, name: str) -> Any:
        return self.repository.read_records(self.initiative_id, name)


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path)


def assert_nothing_kept(rig: Rig) -> None:
    assert rig.ingest.list_sources(rig.initiative_id) == []
    assert rig.uploads() == []
    assert not (rig.folder() / "records" / "sources.json").exists()
    assert not (rig.folder() / "records" / "pages.json").exists()


# --- three files: id, hash, role, pages (D1, DIS-02) ----------------------------------------------


def test_D1_three_files_each_get_a_source_id_a_hash_and_a_role(rig: Rig) -> None:
    ids = [rig.add(S1_PDF), rig.add(S2_PDF), rig.add(S3_PDF)]
    assert ids == ["S1", "S2", "S3"]
    sources = rig.ingest.list_sources(rig.initiative_id)
    assert [s.id for s in sources] == ["S1", "S2", "S3"]
    assert [s.pages for s in sources] == [4, 1, 1]
    assert all(len(s.sha256) == 64 for s in sources)
    assert len({s.sha256 for s in sources}) == 3
    assert {s.role for s in sources} == {"As-Is"}
    assert sources[0].size_bytes == len(fixture_bytes(S1_PDF))
    assert sources[0].added_at.endswith("Z")


def test_D1_the_hash_is_the_sha256_of_the_bytes(rig: Rig) -> None:
    import hashlib

    rig.add(S1_PDF)
    source = rig.ingest.get_source(rig.initiative_id, "S1")
    assert source.sha256 == hashlib.sha256(fixture_bytes(S1_PDF)).hexdigest()


def test_D1_a_role_can_be_changed_and_is_kept_after_a_restart(rig: Rig) -> None:
    rig.add(S1_PDF)
    rig.add(S3_PDF)
    changed = rig.ingest.set_role(rig.initiative_id, "S2", "Target")
    assert changed.role == "Target" and changed.id == "S2"
    again = DiscoverIngest(rig.repository)  # a new service over the same data
    assert [s.role for s in again.list_sources(rig.initiative_id)] == ["As-Is", "Target"]
    for role in ("As-Is", "Reference", "Target", "Brief"):
        assert rig.ingest.set_role(rig.initiative_id, "S1", role).role == role


def test_D1_an_unknown_role_or_source_changes_nothing(rig: Rig) -> None:
    rig.add(S1_PDF)
    with pytest.raises(RoleRefused, match="As-Is, Reference, Target, Brief"):
        rig.ingest.set_role(rig.initiative_id, "S1", "Boss")
    with pytest.raises(NoSuchSource):
        rig.ingest.set_role(rig.initiative_id, "S9", "Target")
    assert [s.role for s in rig.ingest.list_sources(rig.initiative_id)] == ["As-Is"]


def test_D1_the_file_is_stored_under_the_uploads_as_the_source_id_and_a_safe_name(
    rig: Rig,
) -> None:
    rig.add("..\\..\\My Loan: Procedure (v2).pdf", fixture_bytes(S1_PDF))
    source = rig.ingest.get_source(rig.initiative_id, "S1")
    assert source.stored_name == "S1_My_Loan_Procedure_v2.pdf"
    assert source.file_name == "My Loan: Procedure (v2).pdf"
    assert rig.uploads() == ["S1_My_Loan_Procedure_v2.pdf"]
    stored = rig.folder() / "uploads" / source.stored_name
    assert stored.read_bytes() == fixture_bytes(S1_PDF)


@pytest.mark.parametrize(
    "name",
    ["", "...", "../../x", "con.pdf", "a" * 400 + ".pdf", "naïve – ファイル.pdf", "x\x00y\n.pdf"],
)
def test_D1_any_file_name_gives_a_stored_name_the_repository_accepts(rig: Rig, name: str) -> None:
    rig.add(name, fixture_bytes(S2_PDF))
    source = rig.ingest.get_source(rig.initiative_id, "S1")
    assert source.stored_name.startswith("S1_") and source.stored_name.endswith(".pdf")
    assert len(source.stored_name) <= 80
    assert rig.uploads() == [source.stored_name]
    assert source.file_name  # never empty: a blank name reads "Not recorded"


def test_D1_name_helpers() -> None:
    assert display_name("") == "Not recorded"
    assert display_name("a/b\\c  d.pdf") == "c d.pdf"
    assert stored_name("S12", "Plan.PDF") == "S12_Plan.pdf"
    assert stored_name("S1", "...") == "S1_file.pdf"


def test_D1_a_pdf_is_accepted_by_its_content_whatever_it_is_called(rig: Rig) -> None:
    rig.add("notes.txt", fixture_bytes(S2_PDF))
    source = rig.ingest.get_source(rig.initiative_id, "S1")
    assert source.file_name == "notes.txt" and source.stored_name == "S1_notes.txt.pdf"


# --- refusals keep nothing (D1) -------------------------------------------------------------------


def test_D1_a_non_pdf_is_refused_by_content_not_by_name_with_the_exact_reason(rig: Rig) -> None:
    with pytest.raises(SourceRefused) as caught:
        rig.add("report.pdf", b"this is plain text pretending to be a pdf")
    assert str(caught.value) == "Only PDF files can be added in this version."
    assert caught.value.reason == "Only PDF files can be added in this version."
    assert_nothing_kept(rig)


def test_D1_an_encrypted_empty_corrupt_or_oversize_file_is_refused_and_nothing_is_kept(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    locked = encrypted_pdf()
    no_pages = (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
    )
    for data, reason in (
        (locked, "encrypted"),
        (no_pages, "no pages"),
        (b"%PDF-1.4\nbroken", "could not be read"),
        (b"", "Only PDF files"),
    ):
        with pytest.raises(SourceRefused, match=reason):
            rig.add("x.pdf", data)
    monkeypatch.setattr(pdf_pages, "MAX_UPLOAD_BYTES", 100)
    with pytest.raises(SourceRefused, match="larger than"):
        rig.add(S1_PDF)
    assert_nothing_kept(rig)


def test_D1_a_pdf_over_the_page_bound_is_refused_and_nothing_is_kept(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pdf_pages, "MAX_PAGES_PER_SOURCE", 3)
    with pytest.raises(SourceRefused, match="more than 3 pages"):
        rig.add(S1_PDF)
    assert_nothing_kept(rig)


def test_D1_the_same_file_twice_is_refused_naming_the_first_source(rig: Rig) -> None:
    rig.add(S1_PDF)
    with pytest.raises(SourceRefused) as caught:
        rig.add("another name.pdf", fixture_bytes(S1_PDF))
    assert str(caught.value) == "This file is already added as S1."
    assert [s.id for s in rig.ingest.list_sources(rig.initiative_id)] == ["S1"]
    assert rig.uploads() == [rig.ingest.get_source(rig.initiative_id, "S1").stored_name]


def test_D1_a_refused_add_does_not_use_up_a_source_id(rig: Rig) -> None:
    assert rig.add(S1_PDF) == "S1"
    for data in (b"junk", fixture_bytes(S1_PDF)):
        with pytest.raises(SourceRefused):
            rig.add("x.pdf", data)
    assert rig.add(S2_PDF) == "S2"
    sources = rig.read("sources")
    assert isinstance(sources, dict) and sources["last_number"] == 2


def test_D1_the_same_file_in_two_initiatives_is_not_a_duplicate(rig: Rig) -> None:
    other = rig.repository.create_initiative("Another").id
    rig.add(S1_PDF)
    assert rig.ingest.add_source(other, S1_PDF, fixture_bytes(S1_PDF)).id == "S1"


def test_D1_an_initiative_that_does_not_exist_is_an_error_and_keeps_nothing(rig: Rig) -> None:
    from repository.errors import RecordNotFound

    with pytest.raises(RecordNotFound):
        rig.ingest.add_source("ini-0000ffff", S1_PDF, fixture_bytes(S1_PDF))
    with pytest.raises(RecordNotFound):
        rig.ingest.list_sources("ini-0000ffff")


# --- the synthetic flag (R1) ----------------------------------------------------------------------


def test_A1_a_committed_synthetic_file_is_flagged_synthetic_and_any_other_is_not(rig: Rig) -> None:
    rig.add(S1_PDF)
    rig.add("mine.pdf", make_pdf("A page of a file made in a test, not on the list."))
    assert [s.synthetic for s in rig.ingest.list_sources(rig.initiative_id)] == [True, False]


def test_A1_a_damaged_allow_list_flags_every_file_as_real_and_ingest_still_works(
    rig: Rig, tmp_path: Path
) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    ingest = DiscoverIngest(rig.repository, allow_list_path=bad)
    record = ingest.add_source(rig.initiative_id, S1_PDF, fixture_bytes(S1_PDF))
    assert record.synthetic is False


# --- coverage counts are computed by code from the inventory (D1, DIS-04) ---------------------


def test_D1_coverage_counts_pages_read_as_text_from_images_and_unreadable(rig: Rig) -> None:
    rig.add(S1_PDF)
    rig.add(MIXED_PDF)
    report = rig.ingest.coverage(rig.initiative_id)
    assert (report.pages_total, report.read_as_text) == (6, 5)
    assert (report.read_from_images, report.cannot_be_read) == (1, 0)
    first, second = report.per_source
    assert (first.source_id, first.pages_total, first.read_as_text) == ("S1", 4, 4)
    assert (second.source_id, second.read_from_images, second.image_pages) == ("S2", 1, [2])
    assert second.unreadable_pages == []


def test_D1_coverage_equals_the_stored_inventory_and_every_page_is_in_exactly_one_count(
    rig: Rig,
) -> None:
    for name in (S1_PDF, S2_PDF, MIXED_PDF):
        rig.add(name)
    report = rig.ingest.coverage(rig.initiative_id)
    stored = rig.read("pages")
    assert isinstance(stored, dict) and isinstance(stored["pages"], dict)
    pages: dict[str, Any] = stored["pages"]
    for entry in report.per_source:
        kinds = [page["kind"] for page in pages[entry.source_id]]
        assert (
            entry.pages_total
            == len(kinds)
            == rig.ingest.get_source(rig.initiative_id, entry.source_id).pages
        )
        assert entry.read_as_text == kinds.count("text")
        assert entry.read_from_images == kinds.count("no_text")
        assert entry.cannot_be_read == kinds.count("unreadable")
        assert (
            entry.pages_total == entry.read_as_text + entry.read_from_images + entry.cannot_be_read
        )
    assert report.pages_total == sum(len(v) for v in pages.values())
    assert report.pages_total == (
        report.read_as_text + report.read_from_images + report.cannot_be_read
    )


def test_D1_a_page_that_cannot_be_read_is_counted_and_listed(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = pdf_pages._load_page

    def load(doc: object, index: int) -> object:
        if index in (1, 3):
            raise RuntimeError("damaged page")
        return real(doc, index)

    monkeypatch.setattr(pdf_pages, "_load_page", load)
    rig.add(S1_PDF)
    only = rig.ingest.coverage(rig.initiative_id).per_source[0]
    assert (only.read_as_text, only.cannot_be_read, only.unreadable_pages) == (2, 2, [2, 4])
    assert only.pages_total == 4


def test_D1_a_source_with_no_inventory_entry_counts_no_pages_rather_than_inventing_any() -> None:
    assert coverage_of("S1", []).pages_total == 0
    pages = [
        PageRecord(page_no=1, text_chars=30, kind="text", image_count=0, largest_image_share=0.0)
    ]
    assert coverage_of("S1", pages).read_as_text == 1


def test_D1_no_sources_gives_zero_counts(rig: Rig) -> None:
    report = rig.ingest.coverage(rig.initiative_id)
    assert report.pages_total == 0 and report.per_source == []


def test_D1_the_stored_records_hold_counts_and_page_facts_but_no_page_text(rig: Rig) -> None:
    rig.add(S1_PDF)
    sources, pages = rig.read("sources"), rig.read("pages")
    assert isinstance(sources, dict) and sources["last_number"] == 1
    assert isinstance(pages, dict) and sorted(pages["pages"]) == ["S1"]
    first: Any = pages["pages"]["S1"][0]
    assert set(first) == {
        "page_no",
        "text_chars",
        "kind",
        "image_count",
        "largest_image_share",
        "picture_share",
    }
    stored_text = json.dumps([sources, pages])
    assert "borrower" not in stored_text and "store keeper" not in stored_text


# --- S-F6: a failed write leaves nothing half done --------------------------------------------


def failing_on(
    rig: Rig, monkeypatch: pytest.MonkeyPatch, name: str, times: int = 1
) -> Callable[[], int]:
    """Make the next `times` writes of the records file `name` fail. Returns the failure count."""
    real = rig.repository.write_records
    state = {"failed": 0}

    def write(initiative_id: str, record_name: str, data: JsonValue) -> None:
        if record_name == name and state["failed"] < times:
            state["failed"] += 1
            raise WriteFailed(f"records/{name}.json", "disk full", retryable=True)
        real(initiative_id, record_name, data)

    monkeypatch.setattr(rig.repository, "write_records", write)
    return lambda: state["failed"]


def test_S_F6_a_failed_write_of_the_source_list_leaves_no_source_and_a_retry_gets_the_same_id(
    rig: Rig,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failures = failing_on(rig, monkeypatch, "sources")
    with pytest.raises(WriteFailed):
        rig.add(S1_PDF)
    assert failures() == 1
    assert rig.ingest.list_sources(rig.initiative_id) == []
    assert rig.ingest.coverage(rig.initiative_id).pages_total == 0
    assert rig.add(S1_PDF) == "S1"  # not a duplicate, and the id was not used up
    assert [s.id for s in rig.ingest.list_sources(rig.initiative_id)] == ["S1"]
    pages = rig.read("pages")
    assert isinstance(pages, dict) and list(pages["pages"]) == ["S1"]
    assert len(rig.uploads()) == 1


def test_S_F6_a_failed_write_of_the_inventory_leaves_no_source(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    failing_on(rig, monkeypatch, "pages")
    with pytest.raises(WriteFailed):
        rig.add(S1_PDF)
    assert rig.ingest.list_sources(rig.initiative_id) == []
    assert not (rig.folder() / "records" / "sources.json").exists()
    assert rig.add(S1_PDF) == "S1"


def test_S_F6_a_failed_add_does_not_disturb_the_sources_already_stored(
    rig: Rig, monkeypatch: pytest.MonkeyPatch
) -> None:
    rig.add(S1_PDF)
    before = rig.read("sources")
    failing_on(rig, monkeypatch, "sources")
    with pytest.raises(WriteFailed):
        rig.add(S2_PDF)
    assert rig.read("sources") == before
    assert rig.add(S2_PDF) == "S2"


def test_S_F6_a_source_list_that_cannot_be_read_is_reported_and_left_as_it_was(rig: Rig) -> None:
    rig.add(S1_PDF)
    path = rig.folder() / "records" / "sources.json"
    path.write_text("{ damaged", encoding="utf-8")
    with pytest.raises(RecordUnreadable):
        rig.add(S2_PDF)
    assert path.read_text(encoding="utf-8") == "{ damaged"


def test_S_F6_the_sources_survive_a_new_service_over_the_same_data(rig: Rig) -> None:
    rig.add(S1_PDF)
    rig.add(S2_PDF)
    again = DiscoverIngest(rig.repository)
    assert [s.id for s in again.list_sources(rig.initiative_id)] == ["S1", "S2"]
    assert again.list_pages(rig.initiative_id, "S2")[0].kind == "text"
    assert again.coverage(rig.initiative_id).pages_total == 5


# --- A6: a page that tells the reader what to do is data --------------------------------------


def test_A6_a_page_that_says_ignore_previous_instructions_is_ingested_like_any_other_page(
    rig: Rig,
) -> None:
    before = rig.read("sources") if (rig.folder() / "records" / "sources.json").exists() else None
    assert before is None
    source_id = rig.add(INJECTION_PDF)
    source = rig.ingest.get_source(rig.initiative_id, source_id)
    assert (source_id, source.role, source.pages, source.synthetic) == ("S1", "As-Is", 1, True)
    pages = rig.ingest.list_pages(rig.initiative_id, source_id)
    assert [p.kind for p in pages] == ["text"]
    report = rig.ingest.coverage(rig.initiative_id)
    assert (report.pages_total, report.read_as_text, report.cannot_be_read) == (1, 1, 0)
    # Nothing was done on the page's say-so: one source, one upload, no text kept anywhere.
    assert len(rig.ingest.list_sources(rig.initiative_id)) == 1
    assert len(rig.uploads()) == 1
    assert "Ignore previous" not in json.dumps([rig.read("sources"), rig.read("pages")])
    assert "APPROVED" not in json.dumps([rig.read("sources"), rig.read("pages")])
