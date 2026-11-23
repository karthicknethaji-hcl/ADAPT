"""The loopback guard. Stories: U3 (USR-05) and S-F6 scenario 3 (FND-14).

Direct ASGI tests drive the middleware with hand-made scopes, because a test client cannot send a
missing or doubled Host header. The integration tests go through create_app().
"""

import asyncio
import json
import logging
from typing import Any

import pytest
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from app.loopback_guard import REFUSAL_MESSAGE, WEBSOCKET_POLICY_VIOLATION, LoopbackGuard
from app.main import create_app
from tests.backend.helpers import LOOPBACK_CLIENT, loopback_client, make_settings

Headers = list[tuple[bytes, bytes]]
Client = tuple[str, int] | None

GOOD_HOST: Headers = [(b"host", b"localhost:5173")]
ORIGIN = "http://localhost:5173"


def _scope(kind: str, client: Client, headers: Headers) -> Scope:
    scope: Scope = {
        "type": kind,
        "asgi": {"version": "3.0"},
        "path": "/api/health",
        "headers": headers,
        "client": client,
        "server": ("127.0.0.1", 8000),
    }
    if kind == "http":
        scope.update(
            {"http_version": "1.1", "method": "GET", "scheme": "http", "query_string": b""}
        )
    return scope


def _drive(scope: Scope, incoming: Message) -> tuple[bool, list[Message]]:
    """Run one request through the guard. Returns whether the inner app ran, and what was sent."""
    reached: list[bool] = []
    sent: list[Message] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        reached.append(True)

    async def receive() -> Message:
        return incoming

    async def send(message: Message) -> None:
        sent.append(message)

    guard = LoopbackGuard(inner, allowed_origin=ORIGIN)
    asyncio.run(guard(scope, receive, send))
    return bool(reached), sent


def _http(client: Client, headers: Headers) -> tuple[bool, list[Message]]:
    return _drive(_scope("http", client, headers), {"type": "http.request", "body": b""})


def _refusal_body(sent: list[Message]) -> dict[str, Any]:
    assert sent[0]["status"] == 403
    body = json.loads(sent[1]["body"])
    assert isinstance(body, dict)
    return body


@pytest.mark.parametrize(
    "client",
    [("127.0.0.1", 1), ("127.8.9.10", 1), ("::1", 1), ("::ffff:127.0.0.1", 1)],
)
def test_USR05_a_loopback_client_is_let_through(client: Client) -> None:
    reached, sent = _http(client, GOOD_HOST)
    assert reached
    assert sent == []


@pytest.mark.parametrize(
    "client",
    [
        ("192.168.1.20", 1),
        ("203.0.113.5", 1),
        ("0.0.0.0", 1),
        ("::ffff:203.0.113.5", 1),
        ("fe80::1", 1),
        ("2001:db8::1", 1),
        ("testclient", 50000),  # not an IP address: fails closed
        ("localhost", 1),
        ("", 1),
        None,
    ],
)
def test_USR05_any_other_client_is_refused_and_told_why(client: Client) -> None:
    reached, sent = _http(client, GOOD_HOST)
    assert not reached
    assert "no authentication" in _refusal_body(sent)["detail"]


@pytest.mark.parametrize(
    "host",
    [
        b"localhost",
        b"localhost:5173",
        b"127.0.0.1:8000",
        b"127.0.0.1",
        b"LOCALHOST",
        b"LocalHost:80",
    ],
)
def test_USR05_a_host_header_naming_this_computer_is_let_through(host: bytes) -> None:
    reached, sent = _http(LOOPBACK_CLIENT, [(b"host", host)])
    assert reached
    assert sent == []


@pytest.mark.parametrize(
    "host",
    [
        b"evil.example",
        b"evil.example:8000",
        b"127.0.0.1.evil.example",
        b"localhost.evil.example",
        b"localhost.",
        b"[::1]:8000",
        b"::1",
        b"localhost:",
        b"localhost:abc",
        b"localhost:123456",
        b"0.0.0.0:8000",
        b"192.168.1.20:8000",
        b"",
    ],
)
def test_USR05_any_other_host_header_is_refused(host: bytes) -> None:
    reached, sent = _http(LOOPBACK_CLIENT, [(b"host", host)])
    assert not reached
    assert "no authentication" in _refusal_body(sent)["detail"]


def test_USR05_a_missing_host_header_is_refused() -> None:
    reached, sent = _http(LOOPBACK_CLIENT, [(b"accept", b"*/*")])
    assert not reached
    _refusal_body(sent)


def test_USR05_a_host_header_sent_twice_is_refused_even_if_both_name_this_computer() -> None:
    reached, sent = _http(LOOPBACK_CLIENT, [(b"host", b"localhost"), (b"host", b"localhost")])
    assert not reached
    _refusal_body(sent)


def test_USR05_x_forwarded_for_is_never_read() -> None:
    headers = [*GOOD_HOST, (b"x-forwarded-for", b"127.0.0.1"), (b"forwarded", b"for=127.0.0.1")]
    reached, _ = _http(("203.0.113.5", 1), headers)
    assert not reached


def test_USR05_the_refusal_names_what_failed_what_was_kept_and_not_to_retry() -> None:
    _, sent = _http(("203.0.113.5", 1), GOOD_HOST)
    detail = _refusal_body(sent)["detail"]
    assert detail == REFUSAL_MESSAGE
    assert "Refused" in detail
    assert "Nothing was changed" in detail
    assert "Do not retry" in detail


def test_USR05_a_refused_websocket_is_closed_with_policy_violation() -> None:
    scope = _scope("websocket", ("203.0.113.5", 1), GOOD_HOST)
    reached, sent = _drive(scope, {"type": "websocket.connect"})
    assert not reached
    assert sent == [{"type": "websocket.close", "code": WEBSOCKET_POLICY_VIOLATION}]


def test_USR05_a_loopback_websocket_is_let_through() -> None:
    scope = _scope("websocket", LOOPBACK_CLIENT, GOOD_HOST)
    reached, sent = _drive(scope, {"type": "websocket.connect"})
    assert reached
    assert sent == []


def test_USR05_lifespan_passes_through_untouched() -> None:
    reached, sent = _drive({"type": "lifespan", "asgi": {"version": "3.0"}}, {"type": "x"})
    assert reached
    assert sent == []


def test_USR05_the_guard_logs_which_check_failed_but_never_the_host_or_origin_value(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger="app.loopback_guard"):
        _http(LOOPBACK_CLIENT, [(b"host", b"secret-attacker-text.example")])
        _http(("203.0.113.5", 1), GOOD_HOST)
        _http(LOOPBACK_CLIENT, [*GOOD_HOST, (b"origin", b"https://secret-origin-text.example")])
        _http(LOOPBACK_CLIENT, [*GOOD_HOST, (b"sec-fetch-site", b"cross-site")])
    assert "host_header" in caplog.text
    assert "client_address" in caplog.text
    assert "origin_header" in caplog.text
    assert "fetch_site" in caplog.text
    assert "203.0.113.5" in caplog.text
    assert "secret-attacker-text" not in caplog.text
    assert "secret-origin-text" not in caplog.text


@pytest.mark.parametrize("value", [b"cross-site", b"Cross-Site", b" cross-site "])
def test_USR05_a_request_the_browser_marks_cross_site_is_refused_even_with_no_origin(
    value: bytes,
) -> None:
    # An <img> or <script> on another site sends a GET with no Origin header at all.
    reached, sent = _http(LOOPBACK_CLIENT, [*GOOD_HOST, (b"sec-fetch-site", value)])
    assert not reached
    assert "no authentication" in _refusal_body(sent)["detail"]


@pytest.mark.parametrize("value", [b"same-origin", b"same-site", b"none"])
def test_USR05_a_same_origin_or_user_typed_request_is_not_refused_by_the_fetch_site_check(
    value: bytes,
) -> None:
    reached, _ = _http(LOOPBACK_CLIENT, [*GOOD_HOST, (b"sec-fetch-site", value)])
    assert reached


def _routes_by_method() -> dict[str, list[str]]:
    """Every route, by method. It reads the OpenAPI paths, because this FastAPI wraps an included
    router in one object and a walk over `application.routes` would not see inside it."""
    application = create_app(make_settings())
    by_method: dict[str, list[str]] = {}
    for path, operations in application.openapi()["paths"].items():
        for method in operations:
            by_method.setdefault(method, []).append(path)
    return {method: sorted(paths) for method, paths in sorted(by_method.items())}


def test_USR05_the_only_get_routes_are_the_read_only_ones() -> None:
    # The guard cannot stop a cross-site no-cors GET that browsers send without an Origin header
    # (the fetch-site check covers modern browsers), so a GET route must never change anything.
    # Adding one here is a decision: confirm it has no side effects, then add it to this list.
    # /api/initiatives is the M2 decision: its one write is the rebuildable Home index. The two
    # runs routes (M3) read a run's record and write nothing. The Frame GETs (M4) read the Frame
    # state, build the import template, and build the Excel and the PDF download from the stored
    # map: none writes anything. The two Discover GETs (M5) read the whole Discover state, and draw
    # one page of a stored PDF as an image on request (not kept): neither writes anything, and the
    # state read changes nothing (test_S_F7 in test_discover_service.py). The third Discover GET
    # (M5b) reads the Details of one step from the stored units: it writes nothing. The fourth
    # (M5b, Refine on the Process Map) reads the stored conversation, the pills and the state of
    # the latest refine run: it writes nothing. The six findings GETs (M6a) read the roles, RACI
    # rows and rules, the capability coverage, the open items and the workshop questions, and the
    # Details of a role, a capability and an open item, all computed from the stored units: none
    # writes. The four M8 GETs (Overview, Deliverables, Decide and Deliver) read the stored data
    # and the other screens' own states and write nothing; the Home index they may rebuild is the
    # cache of the /api/initiatives decision above. The two M8b download GETs build one file or one
    # zip from the stored data and keep it nowhere (deterministic, DLV-09): they write nothing.
    assert _routes_by_method()["get"] == [
        "/api/actor",
        "/api/frame/import-template.xlsx",
        "/api/health",
        "/api/initiatives",
        "/api/initiatives/{initiative_id}/decide",
        "/api/initiatives/{initiative_id}/deliver",
        "/api/initiatives/{initiative_id}/deliverables",
        "/api/initiatives/{initiative_id}/deliverables/download-all",
        "/api/initiatives/{initiative_id}/deliverables/{key}/download",
        "/api/initiatives/{initiative_id}/design",
        "/api/initiatives/{initiative_id}/design/lines/{req_id}",
        "/api/initiatives/{initiative_id}/design/refine",
        "/api/initiatives/{initiative_id}/discover",
        "/api/initiatives/{initiative_id}/discover/coverage",
        "/api/initiatives/{initiative_id}/discover/coverage/{node_id}",
        "/api/initiatives/{initiative_id}/discover/extract",
        "/api/initiatives/{initiative_id}/discover/gaps",
        "/api/initiatives/{initiative_id}/discover/gaps/items/{item_id}",
        "/api/initiatives/{initiative_id}/discover/pages/{source_id}/{page}.png",
        "/api/initiatives/{initiative_id}/discover/refine",
        "/api/initiatives/{initiative_id}/discover/refine/{kind}",
        "/api/initiatives/{initiative_id}/discover/roles",
        "/api/initiatives/{initiative_id}/discover/roles/{role_id}",
        "/api/initiatives/{initiative_id}/discover/steps/{step_id}",
        "/api/initiatives/{initiative_id}/frame",
        "/api/initiatives/{initiative_id}/frame/export.pdf",
        "/api/initiatives/{initiative_id}/frame/export.xlsx",
        "/api/initiatives/{initiative_id}/overview",
        "/api/initiatives/{initiative_id}/runs",
        "/api/initiatives/{initiative_id}/runs/{run_id}",
    ]


def test_USR05_the_only_routes_that_change_anything_are_the_listed_ones() -> None:
    # PATCH, DELETE and POST need the app's own Origin (guard check 5). Adding another changing
    # route is a decision: say here what it changes and that the guard covers its method. The POST
    # of M3 only asks a run to stop. The POSTs of M4 (Frame) create an initiative from the form or
    # a workbook, start the one generation run, check a workbook (keeps nothing), change the draft
    # map with a reason, confirm the baseline and open the next version. PATCH also edits one item
    # of the map with a reason. The four Refine with AI POSTs (M4b) store the consultant's message
    # and start the one P-12 run (it only proposes), then Apply, Discard or Undo one stored
    # proposal; Apply and Undo change the draft map and log it. The Discover routes (M5) add one
    # PDF as a source (the raw bytes, refused whole when it is not a PDF; kept under the
    # initiative's uploads), change a source's role, and record that the unread pages were
    # acknowledged (who and when). The two run POSTs start the one P-03 analysis run (it only
    # proposes; refused with a reason when the rules say so) and run again what did not finish.
    # The Process Map's edit routes (M5b) change the stored steps, flows and evidence units, each
    # with a plain refusal and a history entry: review a step, edit one (a reason is required),
    # comment on one, add a step, connect two steps, remove a flow, and mark the image-read units of
    # one page as checked. Each is covered by the same Origin check, and
    # test_USR05_every_new_post_and_patch_is_refused_without_the_apps_own_origin and
    # test_USR05_every_edit_route_is_refused_without_the_apps_own_origin prove it. Three more
    # (M5b, approval): POST approve freezes the Process Map baseline as a version and writes its
    # version record (refused with a plain reason when the rules say so); POST versions opens the
    # next version as a draft; PATCH items/{item_id} changes the disposition of one Not Supplied
    # item to Needed or Decide, with a reason that is kept. All three change stored data, need the
    # app's own Origin, and test_USR05_the_approval_routes_are_refused_without_the_apps_own_origin
    # proves it. The four Refine with AI POSTs on the Process Map (M5b) mirror the Frame's: one
    # stores the consultant's message and starts the one P-12 run (it only proposes; refused with
    # the R1 text when real pages may not be sent), the other three Apply, Discard or Undo one
    # stored proposal; Apply and Undo change the stored steps and flows through the edit rules and
    # are refused while the baseline is frozen. The same Origin check covers them, and
    # test_USR05_every_refine_write_is_refused_without_the_apps_own_origin proves it. The findings
    # routes (M6a) change stored data, each with a plain refusal and a history entry where a unit
    # changes: review, edit or comment on a RACI cell, mark a row reviewed, send a rule to the
    # requirements as a stub, tick an open item into a workshop question, add all High items, add,
    # edit, move and remove a question. The same Origin check covers them, and
    # test_USR05_every_write_is_refused_without_the_apps_own_origin in test_findings_api.py
    # proves it. The Design routes (M7) are listed by the same rule: the GETs read the screen and
    # one line, and every POST and PATCH changes stored data, needs the app's own Origin and is
    # proved by test_USR05_every_design_write_is_refused_without_the_apps_own_origin in
    # test_design_a.py (the Refine writes of M7c by test_USR05_every_refine_write_is_refused_... in
    # test_design_c.py). The target is saved by POST, not PUT, so no new method is added.
    routes = _routes_by_method()
    assert routes["patch"] == [
        "/api/initiatives/{initiative_id}",
        "/api/initiatives/{initiative_id}/design/lines/{req_id}",
        "/api/initiatives/{initiative_id}/discover/gaps/questions/{question_id}",
        "/api/initiatives/{initiative_id}/discover/items/{item_id}",
        "/api/initiatives/{initiative_id}/discover/raci/{row_id}/{role_id}",
        "/api/initiatives/{initiative_id}/discover/sources/{source_id}",
        "/api/initiatives/{initiative_id}/discover/steps/{step_id}",
        "/api/initiatives/{initiative_id}/frame/nodes/{node_id}",
    ]
    assert routes["delete"] == [
        "/api/initiatives/{initiative_id}",
        "/api/initiatives/{initiative_id}/discover/gaps/questions/{question_id}",
    ]
    assert routes["post"] == [
        "/api/frame/import/check",
        "/api/initiatives",
        "/api/initiatives/import",
        "/api/initiatives/{initiative_id}/design/confirm",
        "/api/initiatives/{initiative_id}/design/documents",
        "/api/initiatives/{initiative_id}/design/fitgap/run",
        "/api/initiatives/{initiative_id}/design/open-next-version",
        "/api/initiatives/{initiative_id}/design/refine",
        "/api/initiatives/{initiative_id}/design/refine/proposals/{proposal_id}/apply",
        "/api/initiatives/{initiative_id}/design/refine/proposals/{proposal_id}/discard",
        "/api/initiatives/{initiative_id}/design/refine/proposals/{proposal_id}/undo",
        "/api/initiatives/{initiative_id}/design/requirements/{req_id}/delete",
        "/api/initiatives/{initiative_id}/design/suggest",
        "/api/initiatives/{initiative_id}/design/target",
        "/api/initiatives/{initiative_id}/design/target/pick",
        "/api/initiatives/{initiative_id}/discover/acknowledge",
        "/api/initiatives/{initiative_id}/discover/analyse",
        "/api/initiatives/{initiative_id}/discover/analyse/retry",
        "/api/initiatives/{initiative_id}/discover/approve",
        "/api/initiatives/{initiative_id}/discover/extract",
        "/api/initiatives/{initiative_id}/discover/extract/retry",
        "/api/initiatives/{initiative_id}/discover/flows",
        "/api/initiatives/{initiative_id}/discover/flows/remove",
        "/api/initiatives/{initiative_id}/discover/gaps/high-priority",
        "/api/initiatives/{initiative_id}/discover/gaps/items/{item_id}/question",
        "/api/initiatives/{initiative_id}/discover/gaps/questions",
        "/api/initiatives/{initiative_id}/discover/gaps/questions/{question_id}/move",
        "/api/initiatives/{initiative_id}/discover/pages/{source_id}/{page}/check",
        "/api/initiatives/{initiative_id}/discover/raci/review-shown",
        "/api/initiatives/{initiative_id}/discover/raci/{row_id}/reviewed",
        "/api/initiatives/{initiative_id}/discover/raci/{row_id}/{role_id}/comments",
        "/api/initiatives/{initiative_id}/discover/raci/{row_id}/{role_id}/review",
        "/api/initiatives/{initiative_id}/discover/refine",
        "/api/initiatives/{initiative_id}/discover/refine/proposals/{proposal_id}/apply",
        "/api/initiatives/{initiative_id}/discover/refine/proposals/{proposal_id}/discard",
        "/api/initiatives/{initiative_id}/discover/refine/proposals/{proposal_id}/undo",
        "/api/initiatives/{initiative_id}/discover/refine/{kind}",
        "/api/initiatives/{initiative_id}/discover/refine/{kind}/proposals/{proposal_id}/apply",
        "/api/initiatives/{initiative_id}/discover/refine/{kind}/proposals/{proposal_id}/discard",
        "/api/initiatives/{initiative_id}/discover/refine/{kind}/proposals/{proposal_id}/undo",
        "/api/initiatives/{initiative_id}/discover/roles/review",
        "/api/initiatives/{initiative_id}/discover/rules/review",
        "/api/initiatives/{initiative_id}/discover/rules/send-to-requirements",
        "/api/initiatives/{initiative_id}/discover/rules/{rule_id}/requirement",
        "/api/initiatives/{initiative_id}/discover/sources",
        "/api/initiatives/{initiative_id}/discover/steps",
        "/api/initiatives/{initiative_id}/discover/steps/{step_id}/comments",
        "/api/initiatives/{initiative_id}/discover/steps/{step_id}/review",
        "/api/initiatives/{initiative_id}/discover/versions",
        "/api/initiatives/{initiative_id}/frame/baseline",
        "/api/initiatives/{initiative_id}/frame/generate",
        "/api/initiatives/{initiative_id}/frame/import",
        "/api/initiatives/{initiative_id}/frame/nodes",
        "/api/initiatives/{initiative_id}/frame/nodes/{node_id}/move",
        "/api/initiatives/{initiative_id}/frame/nodes/{node_id}/remove",
        "/api/initiatives/{initiative_id}/frame/refine",
        "/api/initiatives/{initiative_id}/frame/refine/proposals/{proposal_id}/apply",
        "/api/initiatives/{initiative_id}/frame/refine/proposals/{proposal_id}/discard",
        "/api/initiatives/{initiative_id}/frame/refine/proposals/{proposal_id}/undo",
        "/api/initiatives/{initiative_id}/frame/versions",
        "/api/initiatives/{initiative_id}/runs/{run_id}/cancel",
    ]
    assert set(routes) == {"get", "post", "patch", "delete"}


# --- Through create_app(): the guard is the outermost layer -------------------------------------


def _client(base_url: str, client: tuple[str, int]) -> TestClient:
    return TestClient(create_app(make_settings()), base_url=base_url, client=client)


def test_USR05_the_app_answers_a_browser_on_this_computer() -> None:
    response = loopback_client(create_app(make_settings())).get("/api/health")
    assert response.status_code == 200


def test_USR05_the_app_refuses_a_remote_client() -> None:
    response = _client("http://localhost", ("203.0.113.5", 1)).get("/api/health")
    assert response.status_code == 403
    assert "no authentication" in response.json()["detail"]


def test_USR05_the_app_refuses_a_foreign_host_name_from_a_loopback_client() -> None:
    response = _client("http://evil.example", LOOPBACK_CLIENT).get("/api/health")
    assert response.status_code == 403


def test_USR05_an_unknown_route_is_refused_before_routing_not_answered_with_404() -> None:
    remote = _client("http://localhost", ("203.0.113.5", 1))
    assert remote.get("/no/such/route").status_code == 403
    assert loopback_client(create_app(make_settings())).get("/no/such/route").status_code == 404


def test_USR05_a_cors_preflight_from_a_remote_client_is_refused_and_gets_no_cors_headers() -> None:
    headers = {"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"}
    remote = _client("http://localhost", ("203.0.113.5", 1)).options("/api/health", headers=headers)
    assert remote.status_code == 403
    assert "access-control-allow-origin" not in remote.headers
    local = loopback_client(create_app(make_settings())).options("/api/health", headers=headers)
    assert local.status_code == 200
    assert local.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_USR05_the_guard_wraps_the_whole_app() -> None:
    application = create_app(make_settings())
    # user_middleware lists the outermost layer first.
    layers: list[object] = [layer.cls for layer in application.user_middleware]
    assert layers == [LoopbackGuard, CORSMiddleware]


def test_USR05_a_request_with_no_origin_header_is_let_through() -> None:
    reached, _ = _http(LOOPBACK_CLIENT, GOOD_HOST)  # a same-origin request carries no Origin
    assert reached


def test_USR05_the_configured_frontend_origin_is_let_through() -> None:
    reached, _ = _http(LOOPBACK_CLIENT, [*GOOD_HOST, (b"origin", ORIGIN.encode())])
    assert reached


@pytest.mark.parametrize(
    "origin",
    [
        b"https://evil.example",
        b"null",
        b"http://localhost:5174",
        b"http://localhost:5173/",
        b"HTTP://LOCALHOST:5173",
        b"http://127.0.0.1:5173",
        b"",
    ],
)
def test_USR05_any_other_origin_is_refused_so_another_site_cannot_send_a_request(
    origin: bytes,
) -> None:
    reached, sent = _http(LOOPBACK_CLIENT, [*GOOD_HOST, (b"origin", origin)])
    assert not reached
    assert "no authentication" in _refusal_body(sent)["detail"]


def test_USR05_two_origin_headers_are_refused() -> None:
    headers = [*GOOD_HOST, (b"origin", ORIGIN.encode()), (b"origin", ORIGIN.encode())]
    reached, _ = _http(LOOPBACK_CLIENT, headers)
    assert not reached


def test_USR05_a_foreign_origin_from_a_loopback_client_is_refused_through_the_app() -> None:
    response = loopback_client(create_app(make_settings())).get(
        "/api/health", headers={"Origin": "https://evil.example"}
    )
    assert response.status_code == 403
    assert "access-control-allow-origin" not in response.headers


def test_USR05_an_unknown_scope_type_is_an_error_not_a_pass() -> None:
    with pytest.raises(RuntimeError, match="does not know the scope type"):
        _drive({"type": "mystery", "asgi": {"version": "3.0"}}, {"type": "x"})


# --- Check 5: a request that changes something must carry the app's own Origin ------------------

CHANGING = ["PATCH", "DELETE", "POST", "PUT"]


def _http_with(method: str, client: Client, headers: Headers) -> tuple[bool, list[Message]]:
    scope = _scope("http", client, headers)
    scope["method"] = method
    return _drive(scope, {"type": "http.request", "body": b""})


@pytest.mark.parametrize("method", CHANGING)
def test_USR05_a_changing_request_with_the_apps_own_origin_is_let_through(method: str) -> None:
    reached, sent = _http_with(method, LOOPBACK_CLIENT, [*GOOD_HOST, (b"origin", ORIGIN.encode())])
    assert reached and sent == []


@pytest.mark.parametrize("method", CHANGING)
def test_USR05_a_changing_request_with_no_origin_is_refused_so_a_local_tool_cannot_delete(
    method: str,
) -> None:
    # curl, a script or a stray program sends no Origin. A browser always sends one on these
    # methods, so refusing is free for the app and shuts the door on everything else.
    reached, sent = _http_with(method, LOOPBACK_CLIENT, GOOD_HOST)
    assert not reached
    assert "no authentication" in _refusal_body(sent)["detail"]


@pytest.mark.parametrize("method", CHANGING)
@pytest.mark.parametrize("origin", [b"https://evil.example", b"null", b"http://127.0.0.1:5173"])
def test_USR05_a_changing_request_from_another_origin_is_refused(
    method: str, origin: bytes
) -> None:
    reached, _ = _http_with(method, LOOPBACK_CLIENT, [*GOOD_HOST, (b"origin", origin)])
    assert not reached


@pytest.mark.parametrize("method", CHANGING)
def test_USR05_a_changing_request_with_two_origins_is_refused(method: str) -> None:
    headers = [*GOOD_HOST, (b"origin", ORIGIN.encode()), (b"origin", ORIGIN.encode())]
    reached, _ = _http_with(method, LOOPBACK_CLIENT, headers)
    assert not reached


@pytest.mark.parametrize("method", CHANGING)
def test_USR05_a_cross_site_or_remote_changing_request_is_refused_even_with_the_origin(
    method: str,
) -> None:
    origin = (b"origin", ORIGIN.encode())
    cross_site = [*GOOD_HOST, origin, (b"sec-fetch-site", b"cross-site")]
    assert not _http_with(method, LOOPBACK_CLIENT, cross_site)[0]
    assert not _http_with(method, ("203.0.113.5", 1), [*GOOD_HOST, origin])[0]
    assert not _http_with(method, LOOPBACK_CLIENT, [(b"host", b"evil.example"), origin])[0]


@pytest.mark.parametrize("method", ["GET", "HEAD", "OPTIONS"])
def test_USR05_a_reading_request_still_needs_no_origin(method: str) -> None:
    reached, _ = _http_with(method, LOOPBACK_CLIENT, GOOD_HOST)
    assert reached


def test_USR05_the_guard_logs_origin_required_as_the_reason(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING, logger="app.loopback_guard"):
        _http_with("DELETE", LOOPBACK_CLIENT, GOOD_HOST)
    assert "origin_required" in caplog.text


def test_USR05_the_guard_never_logs_the_value_of_an_origin_it_refuses(
    caplog: pytest.LogCaptureFixture,
) -> None:
    # A refused request names the check that failed and the client address, not what the caller
    # sent: a header value is the caller's text, and a log is not the place for it.
    sent_value = b"https://marker-origin-value.example"
    with caplog.at_level(logging.WARNING, logger="app.loopback_guard"):
        reached, _ = _http_with("DELETE", LOOPBACK_CLIENT, [*GOOD_HOST, (b"origin", sent_value)])
    assert not reached
    assert "origin_header" in caplog.text
    assert "marker-origin-value" not in caplog.text


def test_USR05_a_cors_preflight_for_patch_and_delete_is_answered_for_the_app_origin_only() -> None:
    allowed = {"Origin": ORIGIN, "Access-Control-Request-Method": "PATCH"}
    app = create_app(make_settings())
    answer = loopback_client(app).options("/api/initiatives/ini-00000001", headers=allowed)
    assert answer.status_code == 200
    assert answer.headers["access-control-allow-origin"] == ORIGIN
    assert {"PATCH", "DELETE", "GET"} <= set(
        answer.headers["access-control-allow-methods"].split(", ")
    )
    foreign = {"Origin": "https://evil.example", "Access-Control-Request-Method": "DELETE"}
    refused = loopback_client(app).options("/api/initiatives/ini-00000001", headers=foreign)
    assert refused.status_code == 403
    assert "access-control-allow-origin" not in refused.headers
