"""Preflight: what to run before a demo (M9; spec 00 section 9 readiness gates). No screen.

Run it with `scripts/preflight.ps1`. It checks, and prints one line each:
  1. the settings load, and which AI switches are on (a state, never a key);
  2. the backend is set to listen on this computer only, and, when it is running, that it answers
     here and does not answer on this computer's network addresses (USR-05);
  3. the data folder exists and can be written to; a synced folder is a warning only (FND-15);
  4. the SWIFT PTW reference initiative is loaded completely: its stored check result, and the
     source file's SHA-256 against the recorded one (REF-02, REF-06);
  5. one authenticated call to the Anthropic API from Python, through the gateway, when live AI is
     switched on. It is skipped, and says so, when it is off. `--no-call` skips it on purpose.

It never prints the API key, a proxy password, or any document text. Exit code 0 when nothing
FAILED (a WARN or a SKIP is printed, not a failure), 1 otherwise, 2 when settings do not load.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import socket
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from app import config
from app.config import (
    DATA_DIR_OVERRIDE_VARIABLE,
    ConfigError,
    Settings,
    describe_key_source,
    load_settings,
)
from app.synced_folder import synced_folder_hint
from loaders.reference_manifest import Manifest

Status = Literal["PASS", "WARN", "FAIL", "SKIP"]


@dataclass(frozen=True)
class Check:
    name: str
    status: Status
    detail: str


def _flag(value: bool) -> str:
    return "ON" if value else "off"


def check_switches(settings: Settings) -> Check:
    """The three AI switches, as states. Live AI on the reference data needs two of them."""
    key = "present" if settings.anthropic_api_key is not None else "ABSENT"
    detail = (
        f"LIVE_AI_ENABLED {_flag(settings.live_ai_enabled)}, "
        f"LIVE_AI_ON_REFERENCE_DATA {_flag(settings.live_ai_on_reference_data)}, "
        f"LIVE_AI_ON_NON_SYNTHETIC_DATA {_flag(settings.live_ai_on_non_synthetic_data)}; "
        f"API key {key} (never shown)"
    )
    return Check("AI switches", "PASS", detail)


def check_loopback_setting(settings: Settings) -> Check:
    if settings.app_host != config.LOOPBACK_HOST:
        return Check("Loopback setting", "FAIL", f"APP_HOST is {settings.app_host}, not 127.0.0.1")
    return Check("Loopback setting", "PASS", f"APP_HOST is 127.0.0.1, port {settings.app_port}")


def _other_addresses() -> list[str]:
    try:
        found = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        return []
    return sorted({str(item[4][0]) for item in found if not str(item[4][0]).startswith("127.")})


def _connects(address: str, port: int, timeout: float) -> bool:
    try:
        with socket.create_connection((address, port), timeout=timeout):
            return True
    except OSError:
        return False


def check_backend_reach(
    settings: Settings,
    *,
    addresses: Callable[[], list[str]] = _other_addresses,
    connects: Callable[[str, int, float], bool] = _connects,
    fetch: Callable[[str], int] | None = None,
) -> Check:
    """When the backend runs: it answers on 127.0.0.1 and on no other address of this computer."""
    port = settings.app_port
    if not connects(config.LOOPBACK_HOST, port, 1.0):
        return Check(
            "Backend reach", "SKIP", f"nothing is listening on 127.0.0.1:{port} (not started)"
        )
    exposed = [a for a in addresses() if connects(a, port, 0.5)]
    if exposed:
        return Check(
            "Backend reach",
            "FAIL",
            f"port {port} also answers on {', '.join(exposed)}: it is open to the network",
        )
    get = fetch or _http_status
    code = get(f"http://{config.LOOPBACK_HOST}:{port}/api/initiatives")
    if code != 200:
        return Check("Backend reach", "FAIL", f"GET /api/initiatives answered {code}")
    return Check("Backend reach", "PASS", "answers on 127.0.0.1 only; GET /api/initiatives is 200")


CRLF = chr(13) + chr(10)


def _http_status(url: str) -> int:
    """The status of a GET to this computer, by a plain socket: no proxy setting can send a request
    for 127.0.0.1 anywhere else, and no HTTP client is imported (only the gateway may)."""
    host_and_path = url.split("://", 1)[-1]
    host, _, path = host_and_path.partition("/")
    name, _, port = host.partition(":")
    try:
        with socket.create_connection((name, int(port or 80)), timeout=5) as connection:
            request = (
                f"GET /{path} HTTP/1.0"
                + CRLF
                + f"Host: {host}"
                + CRLF
                + "Connection: close"
                + CRLF
                + CRLF
            )
            connection.sendall(request.encode("ascii"))
            first = connection.makefile("rb").readline().decode("latin-1").split()
    except OSError, ValueError:
        return 0
    return int(first[1]) if len(first) > 1 and first[1].isdigit() else 0


def check_data_folder(data_dir: Path) -> Check:
    """The folder exists (it is never made here: a typo would pass), takes a write, and is not
    inside a synced folder."""
    if not data_dir.is_dir():
        return Check("Data folder", "FAIL", f"{data_dir.name}: there is no such folder")
    try:
        probe = data_dir / ".preflight-write-test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as error:
        return Check(
            "Data folder", "FAIL", f"{data_dir.name}: cannot be written ({type(error).__name__})"
        )
    folders = sorted(p for p in (data_dir / "initiatives").glob("ini-*") if p.is_dir())
    hint = synced_folder_hint(data_dir, os.environ)
    if hint is not None:
        return Check("Data folder", "WARN", f"{data_dir.name}: writable, but {hint} (FND-15)")
    note = (
        f"; the folder is set by {DATA_DIR_OVERRIDE_VARIABLE}, not by the settings"
        if os.environ.get(DATA_DIR_OVERRIDE_VARIABLE, "").strip()
        else ""
    )
    return Check(
        "Data folder",
        "PASS",
        f"{data_dir.name}: writable, {len(folders)} initiative folder(s){note}",
    )


def check_data_dir_variable(settings: Settings) -> Check | None:
    """DATA_DIR set in the process environment is NOT what moves the app: `.env` is read first. Say
    so, when it names a folder the app is not using; and name the one that does move it."""
    named = os.environ.get("DATA_DIR", "").strip()
    if not named or os.environ.get(DATA_DIR_OVERRIDE_VARIABLE, "").strip():
        return None
    folder = Path(named)
    folder = folder if folder.is_absolute() else config.REPO_ROOT / folder
    if folder.resolve() == settings.data_dir.resolve():
        return None
    return Check(
        "DATA_DIR variable",
        "WARN",
        f"DATA_DIR is set to {folder.name} in the environment but the app uses "
        f"{settings.data_dir.name}: the env file is read first. "
        f"Use {DATA_DIR_OVERRIDE_VARIABLE} to run on another folder",
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_reference(
    data_dir: Path, demo_dir: Path, manifest: Manifest | None = None
) -> list[Check]:
    """REF-02 and REF-06: the file is the recorded one and the stored load check came out clean."""
    manifest = manifest or Manifest()
    checks: list[Check] = []
    source = demo_dir / manifest.file_name
    if not source.is_file():
        checks.append(
            Check("Reference file", "FAIL", f"{manifest.file_name} is absent from {demo_dir.name}")
        )
    elif _sha256(source) != manifest.file_sha256:
        checks.append(
            Check("Reference file", "FAIL", "its SHA-256 differs from the recorded one (REF-02)")
        )
    else:
        checks.append(Check("Reference file", "PASS", "present, SHA-256 equals the recorded value"))
    head_path = data_dir / "initiatives" / manifest.initiative_id / "initiative.json"
    try:
        head = json.loads(head_path.read_text(encoding="utf-8"))
        record = head["load"]
        state = record["state"]
        problems = record["problems"]
        failed = [c for c in record["checks"] if not c.get("ok", False)]
    except OSError, ValueError, KeyError, TypeError:
        checks.append(Check("Reference load", "FAIL", "no readable load record: it was not loaded"))
        return checks
    if state != "loaded" or problems or failed:
        checks.append(
            Check(
                "Reference load",
                "FAIL",
                f"state {state}, {len(problems)} problem(s), {len(failed)} failed count check(s)",
            )
        )
    else:
        checks.append(
            Check(
                "Reference load",
                "PASS",
                f"loaded, {len(record['checks'])} count checks, none failed",
            )
        )
    return checks


def _reason(lines: list[str]) -> str:
    """The last few lines the call printed, trimmed, with anything key-shaped removed."""
    kept = [re.sub(r"sk-[A-Za-z0-9_\-]+", "[key]", line.strip()) for line in lines if line.strip()]
    return " | ".join(kept[-3:])[:300]


def check_authenticated_call(
    settings: Settings,
    *,
    skip: bool,
    runner: Callable[[Settings, list[str]], bool] | None = None,
) -> Check:
    """One short chat call through the gateway (smoke steps 1 and 2). A failure says why."""
    if skip:
        return Check("Authenticated call", "SKIP", "skipped on request (--no-call)")
    if not settings.live_ai_enabled:
        return Check("Authenticated call", "SKIP", "LIVE_AI_ENABLED is off, so no call was made")
    lines: list[str] = []
    ok = (runner or _smoke_runner)(settings, lines)
    if ok:
        return Check("Authenticated call", "PASS", "one chat call through the gateway")
    return Check("Authenticated call", "FAIL", f"the call failed: {_reason(lines)}")


def _smoke_runner(settings: Settings, lines: list[str]) -> bool:
    from ai.gateway import Gateway
    from ai.smoke import run

    return bool(run(Gateway(settings), lines.append, extended=False))


def run_all(settings: Settings, *, no_call: bool = False) -> list[Check]:
    checks = [
        check_switches(settings),
        check_loopback_setting(settings),
        check_backend_reach(settings),
    ]
    checks.append(check_data_folder(settings.data_dir))
    variable = check_data_dir_variable(settings)
    if variable is not None:
        checks.append(variable)
    checks += check_reference(settings.data_dir, settings.demo_data_dir)
    checks.append(check_authenticated_call(settings, skip=no_call))
    return checks


def main(argv: list[str] | None = None) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Checks to run before a demo.")
    parser.add_argument("--no-call", action="store_true", help="skip the authenticated API call")
    args = parser.parse_args(argv)
    try:
        settings = load_settings(config.ENV_FILE)
    except ConfigError as error:
        print(f"Configuration problem. {error}")
        return 2
    print(
        f"API key source: {describe_key_source(settings, config.ENV_FILE)} (the key is never shown)"
    )
    checks = run_all(settings, no_call=args.no_call)
    for check in checks:
        print(f"{check.status:<5} {check.name}: {check.detail}")
    failed = [c for c in checks if c.status == "FAIL"]
    print()
    print(f"Preflight: {len(failed)} failed, {sum(c.status == 'SKIP' for c in checks)} skipped.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
