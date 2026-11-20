"""Structural test. Story: A1 (AIS-01): no other code imports the Anthropic SDK."""

import ast
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"


def _imports_sdk(path: Path) -> bool:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            names = [node.module]
        if any(name == "anthropic" or name.startswith("anthropic.") for name in names):
            return True
    return False


def test_A1_only_the_gateway_imports_the_sdk() -> None:
    files = sorted(BACKEND.rglob("*.py"))
    assert files, "no backend files found: the test would pass for the wrong reason"
    importers = [path.relative_to(BACKEND).as_posix() for path in files if _imports_sdk(path)]
    assert importers == ["ai/gateway.py"]
