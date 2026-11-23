from pathlib import Path

import pytest

from app import config
from tests.backend.helpers import ENV_NAMES


@pytest.fixture(autouse=True)
def empty_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Every test starts with no relevant environment variables and no real .env file.

    Two guards, so no test can open the real .env by forgetting an argument: config.ENV_FILE (what
    the entry points read) points at a file that does not exist, and the tripwire variable makes any
    attempt to read the real file an error.
    """
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / "no-such-env-file")
    monkeypatch.setenv(config.FORBID_REAL_ENV_VARIABLE, "1")


@pytest.fixture(autouse=True)
def five_pages_per_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """The product asks about 3 pages in one extraction call (23 Nov 2026, was 5). Most Discover
    tests were written with the 5-page shape of their scripted replies, so they keep it here; the
    tests of the real limit set it back (tests/backend/test_discover_dense_page.py)."""
    from discover import stage_units

    monkeypatch.setattr(stage_units, "P03_MAX_PAGES_PER_CALL", 5)
