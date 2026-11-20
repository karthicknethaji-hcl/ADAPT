"""Refuse any request that does not come from this computer (spec 08 USR-05; spec 01 FND-14).

The app has no authentication, so it must only ever answer the person at this keyboard. This is a
pure ASGI middleware that checks two things on every HTTP and websocket request:

1. The client address is a loopback IP address (127.0.0.0/8, ::1, or an IPv4-mapped loopback).
   A missing or unreadable address is refused: the guard fails closed.
2. The Host header is present exactly once and names 127.0.0.1 or localhost, with or without a port.
   This stops a web page on another site from reaching the app through a rebinding trick, where
   the browser is on this computer but the name it used is not.

Both checks run on every route, including unknown ones and CORS preflight, because the guard is the
outermost middleware. Forwarding headers such as X-Forwarded-For are never read. The launcher also
starts uvicorn with proxy_headers off, so nothing upstream can rewrite the client address.

WHAT THIS DOES NOT DO: it does not stop the socket from binding. If the server is started with
`--host 0.0.0.0` (or UVICORN_HOST), the port is open to the network and only this guard answers.
Always start the app with `python -m app`, never with `uvicorn --host` or `--workers`.
"""

import ipaddress
import logging
from typing import Final

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

logger = logging.getLogger(__name__)

ALLOWED_HOSTNAMES: Final = frozenset({"127.0.0.1", "localhost"})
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


def _is_loopback_host_header(scope: Scope) -> bool:
    values = [value for name, value in scope.get("headers", []) if name.lower() == b"host"]
    if len(values) != 1:  # missing, or sent twice
        return False
    host, separator, port = values[0].decode("latin-1").partition(":")
    if separator and not (port.isascii() and port.isdigit() and len(port) <= 5):
        return False  # also rejects an unbracketed IPv6 literal and a bracketed one
    return host.lower() in ALLOWED_HOSTNAMES


def _refusal_reason(scope: Scope) -> str | None:
    """The reason a request is refused, or None if it may proceed."""
    if not _is_loopback_client(scope.get("client")):
        return "client_address"
    if not _is_loopback_host_header(scope):
        return "host_header"
    return None


class LoopbackGuard:
    """ASGI middleware. Lifespan scopes pass through; HTTP and websocket scopes are checked."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        reason = _refusal_reason(scope)
        if reason is None:
            await self.app(scope, receive, send)
            return
        # Log which check failed and the client address. The Host value is attacker-controlled
        # text and is never logged.
        client = scope.get("client")
        address = client[0][:MAX_LOGGED_ADDRESS_CHARS] if client else "unknown"
        logger.warning("Refused a request: %s check failed (client %s)", reason, address)
        if scope["type"] == "websocket":
            await receive()  # the connect event; answering it with a close rejects the handshake
            await send({"type": "websocket.close", "code": WEBSOCKET_POLICY_VIOLATION})
            return
        await JSONResponse({"detail": REFUSAL_MESSAGE}, status_code=403)(scope, receive, send)
