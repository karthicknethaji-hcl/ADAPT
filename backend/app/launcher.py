"""The one way to start the app (spec 08 USR-05, story U3; spec 01 FND-14, story S-F6 scenario 3).

Run from backend/ with the project venv: `python -m app`.

The launcher loads and validates the settings first. If APP_HOST is anything but 127.0.0.1 it
prints why (the app has no authentication) and exits without starting a server. Otherwise it calls
uvicorn itself with that host and APP_PORT, so `--host`, `--port` and UVICORN_HOST on a command
line or in the shell cannot move the listener. It also fixes:
- workers=1 and reload=False: the repository's per-path lock lives in one process, so there must
  be exactly one. Never start the app with `uvicorn --workers`.
- proxy_headers=False: uvicorn would otherwise trust X-Forwarded-For from the addresses in
  FORWARDED_ALLOW_IPS, and a value of `*` would let a remote client claim to be loopback.

WHAT THIS DOES NOT DO: if someone starts the app with `uvicorn app.main:app --host 0.0.0.0`
instead, the socket still binds on every interface and the launcher is not involved. The loopback
guard then refuses every request from a non-loopback client or Host header, but the port itself is
open. Use this launcher.
"""

import sys
from typing import Final

import uvicorn

from app import main
from app.config import ConfigError

EXIT_CONFIG_ERROR: Final = 2


def run() -> int:
    """Start the server and return an exit code. A configuration error returns EXIT_CONFIG_ERROR."""
    try:
        settings = main.entry_point_settings()
        application = main.create_app(settings)
    except ConfigError as error:
        print(f"Blueprint Studio did not start. {error}", file=sys.stderr)
        return EXIT_CONFIG_ERROR
    uvicorn.run(
        application,
        host=settings.app_host,
        port=settings.app_port,
        workers=1,
        reload=False,
        proxy_headers=False,
    )
    return 0
