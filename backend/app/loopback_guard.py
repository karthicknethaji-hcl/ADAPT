"""Refuse any request that does not come from this computer (spec 08 USR-05; spec 01 FND-14).

The app has no authentication, so it must only ever answer this computer. This is a pure ASGI
middleware that checks five things on every HTTP and websocket request:

1. The client address is a loopback IP address (127.0.0.0/8, ::1, or an IPv4-mapped loopback).
   A missing or unreadable address is refused: the guard fails closed.
2. The Host header is present exactly once and names 127.0.0.1 or localhost, with or without a port.
   This stops a web page on another site from reaching the app through a rebinding trick, where
   the browser is on this computer but the name it used is not.
3. If an Origin header is present it must be the one configured frontend origin. A page on another
   site that makes the browser send a request here carries its own origin, and is refused. CORS
   alone would only stop that page from reading the answer, not from sending the request.
4. A request the browser marks `Sec-Fetch-Site: cross-site` is refused. Browsers send no Origin on
   a cross-site GET or HEAD that is not a CORS request (an <img>, a <script>, a link), so check 3
   alone does not stop those. Every GET route must therefore stay free of side effects, and a test
   pins the list of GET routes so that adding one is a decision. The one write a GET makes is the
   rebuildable Home index (routes/initiatives.py), a derived cache. The Vite dev proxy makes the
   browser's calls same-origin, so it is not affected.
5. A request whose method changes something (anything but GET, HEAD or OPTIONS) must carry exactly
   one Origin header equal to the configured one. A browser always sends Origin on such a request,
   so only the app's own page, or a program that deliberately sets it, can make one. A tool such as
   curl that sends a PATCH or a DELETE with no Origin is refused (M2 change request, gap 13).

Open the app at http://localhost:5173, the configured origin. http://127.0.0.1:5173 loads, and its
GET calls work, but a later POST would carry that other origin and be refused.

All checks run on every route, including unknown ones and CORS preflight, because the guard is the
outermost middleware. Forwarding headers such as X-Forwarded-For are never read. The launcher also
starts uvicorn with proxy_headers off, so nothing upstream can rewrite the client address.

WHAT THIS DOES NOT DO. It does not stop the socket from binding: if the server is started with
`--host 0.0.0.0` (or UVICORN_HOST), the port is open to the network and only this guard answers.
Always start the app with `python -m app`, never with `uvicorn --host` or `--workers`. It also
cannot tell one local program from another: any process on this computer, including a local
forwarder or tunnel that rewrites the Host header, is a loopback client.

Websockets: v1 has no websocket route, and uvicorn serves a websocket upgrade as plain HTTP unless
a websocket library is installed. The branch exists so that adding one later cannot bypass the
guard. Any scope type other than http, websocket and lifespan is an error.
"""

import ipaddress
import logging
from typing import Final

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)

ALLOWED_HOSTNAMES: Final = frozenset({"127.0.0.1", "localhost"})
SAFE_METHODS: Final = frozenset({"GET", "HEAD", "OPTIONS"})
WEBSOCKET_POLICY_VIOLATION: Final = 1008
MAX_LOGGED_ADDRESS_CHARS: Final = 64

REFUSAL_MESSAGE: Final = (
    "Refused. This app has no authentication, so it only answers requests from this computer. "
    "Nothing was changed. Do not retry from this address."
)


def _is_loopback_client(client: tuple[str, int] | None) -> bool:
    if client is None:
        return False
    try:
        address = ipaddress.ip_address(client[0])
    except ValueError:  # a name, an empty string, or anything that is not an IP address
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return address.is_loopback


def _header_values(scope: Scope, name: bytes) -> list[bytes]:
    return [value for key, value in scope.get("headers", []) if key.lower() == name]


def _is_loopback_host_header(scope: Scope) -> bool:
    values = _header_values(scope, b"host")
    if len(values) != 1:  # missing, or sent twice
        return False
    host, separator, port = values[0].decode("latin-1").partition(":")
    if separator and not (port.isascii() and port.isdigit() and len(port) <= 5):
        return False  # also rejects an unbracketed IPv6 literal and a bracketed one
    return host.lower() in ALLOWED_HOSTNAMES


def _is_allowed_origin(scope: Scope, allowed_origin: str) -> bool:
    values = _header_values(scope, b"origin")
    if not values:
        # Same-origin requests, tools such as curl, and cross-site no-cors GETs carry no Origin.
        # The last of these is why check 4 exists and why GET routes must be read-only.
        return True
    return len(values) == 1 and values[0].decode("latin-1") == allowed_origin


def _changes_something_without_an_origin(scope: Scope) -> bool:
    """True for a request that may change data and does not say where it came from. If an Origin
    is present, _is_allowed_origin has already checked there is one and that it is the app's."""
    if scope["type"] != "http":
        return False
    method = str(scope.get("method", "")).upper()
    return method not in SAFE_METHODS and not _header_values(scope, b"origin")


def _is_cross_site_fetch(scope: Scope) -> bool:
    return any(
        value.strip().lower() == b"cross-site" for value in _header_values(scope, b"sec-fetch-site")
    )


def _refusal_reason(scope: Scope, allowed_origin: str) -> str | None:
    """The reason a request is refused, or None if it may proceed."""
    if not _is_loopback_client(scope.get("client")):
        return "client_address"
    if not _is_loopback_host_header(scope):
        return "host_header"
    if not _is_allowed_origin(scope, allowed_origin):
        return "origin_header"
    if _changes_something_without_an_origin(scope):
        return "origin_required"
    if _is_cross_site_fetch(scope):
        return "fetch_site"
    return None


class LoopbackGuard:
    """ASGI middleware. Lifespan scopes pass through; HTTP and websocket scopes are checked."""

    def __init__(self, app: ASGIApp, allowed_origin: str) -> None:
        self.app = app
        self.allowed_origin = allowed_origin

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        kind = scope["type"]
        if kind == "lifespan":
            await self.app(scope, receive, send)
            return
        if kind not in ("http", "websocket"):
            raise RuntimeError(f"The loopback guard does not know the scope type {kind!r}.")
        reason = _refusal_reason(scope, self.allowed_origin)
        if reason is None:
            await self.app(scope, receive, send)
            return
        # Log which check failed and the client address. The Host and Origin values are
        # attacker-controlled text and are never logged.
        client = scope.get("client")
        address = client[0][:MAX_LOGGED_ADDRESS_CHARS] if client else "unknown"
        logger.warning("Refused a request: %s check failed (client %s)", reason, address)
        if kind == "websocket":
            await receive()  # the connect event; answering it with a close rejects the handshake
            await send({"type": "websocket.close", "code": WEBSOCKET_POLICY_VIOLATION})
            return
        await JSONResponse({"detail": REFUSAL_MESSAGE}, status_code=403)(scope, receive, send)
