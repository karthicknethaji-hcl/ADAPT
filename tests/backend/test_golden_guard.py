"""Stories: R2 (the reference goldens) and A2 (the quote golden).

The golden tests skip when the real file is absent, and fail instead when GOLDEN_REQUIRED is set
(M2 change request decision D11: a sign-off run needs the goldens to have RUN, not been skipped).
This test needs no BASF file."""

from pathlib import Path

import pytest

from tests.backend import test_reference_golden as golden


def test_R2_an_absent_real_file_skips_with_the_reason_shown(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(golden, "REAL_FILE", golden.REPO_ROOT / "engagements" / "no-such-file.html")
    monkeypatch.delenv("GOLDEN_REQUIRED", raising=False)
    with pytest.raises(pytest.skip.Exception) as caught:
        golden._require_the_real_file()
    assert "absent" in str(caught.value) and "no-such-file.html" in str(caught.value)


def test_R2_an_absent_real_file_fails_when_golden_required_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(golden, "REAL_FILE", golden.REPO_ROOT / "engagements" / "no-such-file.html")
    monkeypatch.setenv("GOLDEN_REQUIRED", "1")
    with pytest.raises(pytest.fail.Exception, match="GOLDEN_REQUIRED"):
        golden._require_the_real_file()


def test_R2_a_present_file_does_neither(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    present = tmp_path / "here.html"
    present.write_text("x", encoding="utf-8")
    monkeypatch.setattr(golden, "REAL_FILE", present)
    monkeypatch.setenv("GOLDEN_REQUIRED", "1")
    golden._require_the_real_file()  # no skip, no failure


# --- the quote-verifier golden suite (M3) uses the same rule ------------------------------------

from tests.backend import test_verifiers_golden as quote_golden  # noqa: E402


def test_A2_an_absent_input_of_the_quote_golden_skips_with_the_reason_shown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("GOLDEN_REQUIRED", raising=False)
    with pytest.raises(pytest.skip.Exception) as caught:
        quote_golden._missing("engagements/basf-ptw/inputs/x.pdf is absent")
    assert "x.pdf is absent" in str(caught.value) and "not checked" in str(caught.value)


def test_A2_an_absent_input_of_the_quote_golden_fails_when_golden_required_is_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GOLDEN_REQUIRED", "1")
    with pytest.raises(pytest.fail.Exception, match="GOLDEN_REQUIRED"):
        quote_golden._missing("engagements/basf-ptw/inputs/x.pdf is absent")
