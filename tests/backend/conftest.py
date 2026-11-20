from pathlib import Path

import pytest

from app import config
from tests.backend.helpers import ENV_NAMES


@pytest.fixture(autouse=True)
def empty_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Every test starts with no relevant environment variables and no real .env file.

    config.ENV_FILE is what create_app() and the smoke script's main() read. Pointing it at a file
    that does not exist means no test can open the real .env by forgetting an argument.
    """
    for name in ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / "no-such-env-file")
