"""The local actor. Stories: U2 (USR-03, USR-06) and U1 (USR-01, the name and initials)."""

import ast
from pathlib import Path

from fastapi.testclient import TestClient

from app import actor
from app.main import create_app
from tests.backend.helpers import loopback_client, make_settings

BACKEND = Path(__file__).resolve().parents[2] / "backend"


def _assigned_names(path: Path) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Assign):
            names |= {target.id for target in node.targets if isinstance(target, ast.Name)}
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
    return names


def _imports_from(path: Path, module: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module == module:
            found |= {alias.name for alias in node.names}
    return found


def test_U2_the_local_actor_id_is_local() -> None:
    assert actor.LOCAL_ACTOR == "local"


def test_U1_the_local_user_has_the_name_initials_and_role_nethaji_asked_for() -> None:
    # No spec gives these. "Local user" was approved for M1; on 23 Nov 2026 Nethaji asked for his
    # own name and the role Discovery consultant (UIR-10). Dummy display values, not an identity.
    assert (actor.LOCAL_DISPLAY_NAME, actor.LOCAL_INITIALS, actor.LOCAL_ROLE) == (
        "Karthick Nethaji",
        "KN",
        "Discovery consultant",
    )
    assert actor.LOCAL_ACTOR == "local"  # the ID in every record does not change


def test_U1_the_account_menu_gets_the_local_user_from_the_backend() -> None:
    client = loopback_client(create_app(make_settings()))
    response = client.get("/api/actor")
    assert response.status_code == 200
    assert response.json() == {
        "id": "local",
        "name": "Karthick Nethaji",
        "initials": "KN",
        "role": "Discovery consultant",
    }


def test_U1_a_blank_role_is_sent_as_null_so_the_screen_says_not_recorded() -> None:
    assert actor.Actor(id="local", name="N", initials="N").model_dump()["role"] is None


def test_U1_the_actor_endpoint_is_for_this_computer_only() -> None:
    remote = TestClient(
        create_app(make_settings()), base_url="http://localhost", client=("203.0.113.5", 1)
    )
    assert remote.get("/api/actor").status_code == 403


def test_U1_the_frontend_origin_may_read_the_actor_and_no_other_origin_may() -> None:
    client = loopback_client(create_app(make_settings(frontend_origin="http://localhost:5173")))
    allowed = client.get("/api/actor", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    refused = client.get("/api/actor", headers={"Origin": "https://evil.example"})
    assert refused.status_code == 403


def test_U2_the_actor_is_defined_once_and_the_gateway_imports_it() -> None:
    definers = [
        path.relative_to(BACKEND).as_posix()
        for path in sorted(BACKEND.rglob("*.py"))
        if "LOCAL_ACTOR" in _assigned_names(path)
    ]
    assert definers == ["app/actor.py"]
    assert "LOCAL_ACTOR" in _imports_from(BACKEND / "ai" / "gateway.py", "app.actor")
    assert "LOCAL_ACTOR" not in _imports_from(BACKEND / "ai" / "gateway.py", "ai.call_log")


def test_U2_the_gateway_writes_the_local_actor_as_the_user_of_every_call_log_entry() -> None:
    # USR-06. The runtime check is the first success test in test_gateway.py, which asserts that
    # the logged user is "local". This one proves the value comes from the single constant.
    tree = ast.parse((BACKEND / "ai" / "gateway.py").read_text(encoding="utf-8"))
    users = [
        keyword.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        for keyword in node.keywords
        if keyword.arg == "user"
    ]
    assert users, "the gateway no longer sets a user on its call log entry"
    assert all(isinstance(value, ast.Name) and value.id == "LOCAL_ACTOR" for value in users)
