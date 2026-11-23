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


def _names_the_env_file(path: Path) -> bool:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Name) and node.id in {"ENV_FILE", "REAL_ENV_FILE"}:
            return True
        if isinstance(node, ast.Attribute) and node.attr in {"ENV_FILE", "REAL_ENV_FILE"}:
            return True
    return False


# Modules that can send data over a network. Only the gateway may import them (CLAUDE.md rule 6,
# .claude/rules/data-and-security.md). uvicorn, which serves the app, is not on the list.
NETWORK_MODULES = (
    "httpx",
    "httpx2",
    "httpcore",
    "httpcore2",
    "requests",
    "aiohttp",
    "urllib3",
    "urllib.request",
    "http.client",
    "websockets",
    "websocket",
    "socket",
    "ssl",
    "smtplib",
    "ftplib",
)


def _imported_modules(path: Path) -> set[str]:
    """Every module a file imports, with `from a import b` counted as both `a` and `a.b`."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            modules.add(node.module)
            modules |= {f"{node.module}.{alias.name}" for alias in node.names}
    return modules


def _imports_a_network_module(path: Path) -> bool:
    return any(
        module == banned or module.startswith(banned + ".")
        for module in _imported_modules(path)
        for banned in NETWORK_MODULES
    )


def test_A1_only_the_gateway_imports_a_network_client() -> None:
    # Deferred from M0 (finding L4). It reads import statements, so a dynamic import such as
    # importlib.import_module("socket") would not be seen; code review covers that.
    files = sorted(BACKEND.rglob("*.py"))
    assert files, "no backend files found: the test would pass for the wrong reason"
    importers = [
        path.relative_to(BACKEND).as_posix() for path in files if _imports_a_network_module(path)
    ]
    # app/preflight.py opens plain sockets to THIS computer only (its own port and addresses, to
    # show the backend is not open to the network). It sends no data and calls no service.
    assert importers == ["ai/gateway.py", "app/preflight.py"]


def test_A1_the_network_module_check_would_catch_a_planted_import(tmp_path: Path) -> None:
    # A control: each planted file must be flagged, or the test above proves nothing.
    planted = {
        "a.py": "import requests\n",
        "b.py": "from urllib import request\n",
        "c.py": "import http.client as c\n",
        "d.py": "from socket import create_connection\n",
        "e.py": "import httpx2.sub\n",
    }
    clean = {"f.py": "from urllib.parse import urlsplit\nimport ipaddress\n"}
    for name, source in {**planted, **clean}.items():
        (tmp_path / name).write_text(source, encoding="utf-8")
    assert all(_imports_a_network_module(tmp_path / name) for name in planted)
    assert not any(_imports_a_network_module(tmp_path / name) for name in clean)


def test_L5_only_the_entry_points_name_the_real_env_file() -> None:
    # Review finding L5. config.py defines the names; main.py's `app` and smoke.main() are the two
    # entry points that read the file. Nothing else may reach for it.
    named_in = [
        path.relative_to(BACKEND).as_posix()
        for path in sorted(BACKEND.rglob("*.py"))
        if _names_the_env_file(path)
    ]
    # app/preflight.py is the third entry point (a command run before a demo), like smoke.
    # ai/contract_check.py is the fourth (23 Nov 2026: the live API contract check of the
    # performance work, run by scripts/contract-check.ps1, outside the gate like smoke).
    assert named_in == [
        "ai/contract_check.py",
        "ai/smoke.py",
        "app/config.py",
        "app/main.py",
        "app/preflight.py",
    ]


def test_A1_only_the_gateway_imports_the_sdk() -> None:
    files = sorted(BACKEND.rglob("*.py"))
    assert files, "no backend files found: the test would pass for the wrong reason"
    importers = [path.relative_to(BACKEND).as_posix() for path in files if _imports_sdk(path)]
    assert importers == ["ai/gateway.py"]


def test_A1_the_sdk_import_check_catches_both_forms_of_import(tmp_path: Path) -> None:
    """A control: the structure test above would pass for ever if _imports_sdk saw nothing."""
    plain = tmp_path / "plain.py"
    plain.write_text("import anthropic\n", encoding="utf-8")
    from_form = tmp_path / "from_form.py"
    from_form.write_text("from anthropic.types import Message\n", encoding="utf-8")
    clean = tmp_path / "clean.py"
    clean.write_text("import json\nfrom pathlib import Path\n", encoding="utf-8")
    assert _imports_sdk(plain) and _imports_sdk(from_form)
    assert not _imports_sdk(clean)
