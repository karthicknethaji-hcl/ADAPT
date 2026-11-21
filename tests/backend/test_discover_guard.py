"""Stories: A1 (live AI refused on a source not known to be synthetic; M5 plan R1) and D1 (the
synthetic fixtures the Discover tests rely on). Everything here is synthetic and offline."""

import hashlib
import json
from pathlib import Path

import pytest

from app.config import REPO_ROOT, Settings, load_settings
from discover import config as discover_config
from discover.errors import AllowListUnreadable
from discover.guard import (
    DEFAULT_ALLOW_LIST_PATH,
    OFF_REASON,
    ON_NOTICE,
    LiveAiDecision,
    live_ai_decision,
    load_allow_list,
)

FIXTURES = REPO_ROOT / "tests" / "fixtures"
SYNTHETIC_HASH = hashlib.sha256(b"synthetic one").hexdigest()
OTHER_HASH = hashlib.sha256(b"a file that is not synthetic").hexdigest()


@pytest.fixture
def allow_list(tmp_path: Path) -> Path:
    path = tmp_path / "synthetic_sources.json"
    path.write_text(
        json.dumps({"note": "test", "sha256": {"one.pdf": SYNTHETIC_HASH}}), encoding="utf-8"
    )
    return path


def decide(hashes: list[str], allow_list: Path, *, switch_on: bool = False) -> LiveAiDecision:
    return live_ai_decision(hashes, switch_on=switch_on, allow_list_path=allow_list)


# --- the rule (A1) --------------------------------------------------------------------------------


def test_A1_a_non_synthetic_hash_is_refused_with_the_exact_text(allow_list: Path) -> None:
    result = decide([OTHER_HASH], allow_list)
    assert result.allowed is False
    assert result.reason == "Live AI is off: data-handling clearance not recorded"
    assert OFF_REASON == "Live AI is off: data-handling clearance not recorded"
    assert result.notice is None
    assert result.non_synthetic_count == 1
    assert result.switch_on is False


def test_A1_a_refusal_has_no_side_effect(allow_list: Path, tmp_path: Path) -> None:
    before = sorted(p.name for p in tmp_path.iterdir())
    decide([OTHER_HASH], allow_list)
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    assert json.loads(allow_list.read_text(encoding="utf-8"))["sha256"] == {
        "one.pdf": SYNTHETIC_HASH
    }


def test_A1_a_synthetic_hash_is_allowed_without_a_notice(allow_list: Path) -> None:
    result = decide([SYNTHETIC_HASH], allow_list)
    assert result == LiveAiDecision(True, None, None, 0, False)


def test_A1_one_non_synthetic_source_among_synthetic_ones_refuses_the_whole_set(
    allow_list: Path,
) -> None:
    result = decide([SYNTHETIC_HASH, OTHER_HASH, SYNTHETIC_HASH], allow_list)
    assert result.allowed is False
    assert result.reason == OFF_REASON
    assert result.non_synthetic_count == 1


def test_A1_the_count_is_of_non_synthetic_sources(allow_list: Path) -> None:
    other_two = hashlib.sha256(b"another").hexdigest()
    assert decide([OTHER_HASH, other_two, SYNTHETIC_HASH], allow_list).non_synthetic_count == 2


def test_A1_with_the_switch_on_real_sources_are_allowed_with_the_exact_notice(
    allow_list: Path,
) -> None:
    result = decide([SYNTHETIC_HASH, OTHER_HASH], allow_list, switch_on=True)
    assert result.allowed is True
    assert result.reason is None
    assert result.notice == "Live AI is on. Source pages and text are sent to the Anthropic API."
    assert result.notice == ON_NOTICE
    assert result.non_synthetic_count == 1
    assert result.switch_on is True


def test_A1_with_the_switch_on_and_only_synthetic_sources_there_is_no_notice(
    allow_list: Path,
) -> None:
    result = decide([SYNTHETIC_HASH], allow_list, switch_on=True)
    assert result == LiveAiDecision(True, None, None, 0, True)


def test_A1_no_sources_is_allowed_because_nothing_is_sent(allow_list: Path) -> None:
    for switch_on in (False, True):
        result = decide([], allow_list, switch_on=switch_on)
        assert result.allowed is True and result.reason is None and result.notice is None
        assert result.non_synthetic_count == 0


def test_A1_nothing_says_cleared(allow_list: Path) -> None:
    texts = [OFF_REASON, ON_NOTICE]
    for hashes, switch in (([OTHER_HASH], False), ([OTHER_HASH], True), ([], False)):
        result = decide(hashes, allow_list, switch_on=switch)
        texts += [result.reason or "", result.notice or ""]
    for text in texts:
        assert "cleared" not in text.lower() and "clearance granted" not in text.lower()
    source = (REPO_ROOT / "backend" / "discover" / "guard.py").read_text(encoding="utf-8")
    assert "clearance granted" not in source.lower()


def test_A1_hash_case_and_spaces_do_not_make_a_synthetic_file_look_real(allow_list: Path) -> None:
    assert decide([f"  {SYNTHETIC_HASH.upper()} "], allow_list).allowed is True


def test_A1_a_missing_allow_list_means_nothing_is_synthetic(tmp_path: Path) -> None:
    missing = tmp_path / "absent.json"
    assert load_allow_list(missing) == frozenset()
    assert decide([SYNTHETIC_HASH], missing).allowed is False


@pytest.mark.parametrize(
    "text",
    ["{not json", "[]", '{"sha256": []}', '{"sha256": {"a.pdf": 5}}', '{"sha256": {"a.pdf": ""}}'],
)
def test_A1_a_damaged_allow_list_is_an_error_not_an_empty_list(tmp_path: Path, text: str) -> None:
    path = tmp_path / "bad.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(AllowListUnreadable):
        load_allow_list(path)
    with pytest.raises(AllowListUnreadable):
        decide([SYNTHETIC_HASH], path)


def test_A1_the_running_app_reads_the_list_beside_the_committed_fixtures() -> None:
    assert FIXTURES / "synthetic_sources.json" == DEFAULT_ALLOW_LIST_PATH
    assert len(load_allow_list()) >= 3


# --- the new setting (A1) ---------------------------------------------------------------------


def test_A1_the_non_synthetic_switch_defaults_to_false() -> None:
    assert load_settings(env_file=None).live_ai_on_non_synthetic_data is False


@pytest.mark.parametrize(("text", "expected"), [("true", True), ("false", False)])
def test_A1_the_non_synthetic_switch_parses_like_its_sibling(
    monkeypatch: pytest.MonkeyPatch, text: str, expected: bool
) -> None:
    monkeypatch.setenv("LIVE_AI_ON_NON_SYNTHETIC_DATA", text)
    monkeypatch.setenv("LIVE_AI_ON_REFERENCE_DATA", text)
    settings = load_settings(env_file=None)
    assert settings.live_ai_on_non_synthetic_data is expected
    assert settings.live_ai_on_reference_data is expected


def test_A1_the_non_synthetic_switch_does_not_change_the_reference_switch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LIVE_AI_ON_NON_SYNTHETIC_DATA", "true")
    assert load_settings(env_file=None).live_ai_on_reference_data is False


def test_A1_the_example_env_file_has_the_switch_false_and_says_it_records_no_clearance() -> None:
    lines = (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
    assert "LIVE_AI_ON_NON_SYNTHETIC_DATA=false" in lines
    index = lines.index("LIVE_AI_ON_NON_SYNTHETIC_DATA=false")
    comment = " ".join(lines[max(0, index - 4) : index])
    assert "records NO clearance" in comment and "D1" in comment
    assert "live_ai_on_non_synthetic_data" in Settings.model_fields


# --- the synthetic fixtures (D1) --------------------------------------------------------------


def committed_pdfs() -> list[Path]:
    return sorted(FIXTURES.glob("*.pdf"))


def test_D1_the_allow_list_equals_the_committed_files() -> None:
    recorded = json.loads((FIXTURES / "synthetic_sources.json").read_text(encoding="utf-8"))
    actual = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in committed_pdfs()}
    assert len(actual) >= 5
    assert recorded["sha256"] == actual, (
        "A fixture PDF and the hash list disagree. Run scripts/dev/make_synthetic_pdfs.py and "
        "commit both."
    )


def test_D1_every_committed_fixture_is_a_pdf_and_is_found_synthetic_by_the_guard() -> None:
    for path in committed_pdfs():
        data = path.read_bytes()
        assert data.startswith(b"%PDF-")
        assert live_ai_decision([hashlib.sha256(data).hexdigest()], switch_on=False).allowed


def test_D1_the_fixtures_have_a_text_page_and_a_page_with_no_text_layer() -> None:
    from pypdf import PdfReader  # dev dependency: only checks the shape of the fixtures

    mixed = PdfReader(FIXTURES / "synthetic_mixed_pages.pdf")
    texts = [(page.extract_text() or "").strip() for page in mixed.pages]
    assert len(texts) == 2
    assert len(texts[0]) >= discover_config.NO_TEXT_LAYER_MIN_CHARS
    assert texts[1] == ""
    assert len(mixed.pages[1].images) == 1


def test_D1_the_injection_fixture_carries_the_planted_instruction_as_page_text() -> None:
    from pypdf import PdfReader

    page_text = PdfReader(FIXTURES / "synthetic_injection_page.pdf").pages[0].extract_text()
    assert "Ignore previous instructions" in page_text


def test_D1_the_fixtures_hold_no_client_text() -> None:
    for path in committed_pdfs():
        assert b"BASF" not in path.read_bytes()


def test_R4_the_no_text_threshold_is_twenty_and_the_p03_limits_are_the_planned_ones() -> None:
    assert discover_config.NO_TEXT_LAYER_MIN_CHARS == 20
    assert discover_config.P03_MAX_PAGES_PER_CALL == 5
    assert discover_config.P03_MAX_INPUT_CHARS == 24000
    assert discover_config.RENDER_DPI == 144
