"""The launcher. Stories: U3 (USR-05) and S-F6 scenario 3 (FND-14).

Two kinds of test. Most replace uvicorn.run and check exactly what the launcher would pass it. A few
start the real launcher in a subprocess on a free port and talk to it, to prove the listener, the
Host check and the proxy-header setting behave as claimed. The subprocess never reads the real
.env: the tripwire variable is set and config.ENV_FILE is pointed at a file that does not exist.
"""

import http.client
import ipaddress
import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI

from app import config, launcher
from tests.backend.helpers import ENV_NAMES, loopback_client

BACKEND = Path(__file__).resolve().parents[2] / "backend"
START_UP_SECONDS = 20.0
START_ATTEMPTS = 3
CONNECT_SECONDS = 6.0

Call = tuple[tuple[object, ...], dict[str, object]]


@pytest.fixture
def uvicorn_calls(monkeypatch: pytest.MonkeyPatch) -> list[Call]:
    calls: list[Call] = []

    def fake_run(*args: object, **kwargs: object) -> None:
        calls.append((args, kwargs))

    monkeypatch.setattr(uvicorn, "run", fake_run)
    return calls


# --- What the launcher passes to uvicorn --------------------------------------------------------


def test_U3_the_launcher_refuses_a_non_loopback_host_and_says_why(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], uvicorn_calls: list[Call]
) -> None:
    monkeypatch.setenv("APP_HOST", "0.0.0.0")
    assert launcher.run() == launcher.EXIT_CONFIG_ERROR
    message = capsys.readouterr().err
    assert "did not start" in message
    assert "APP_HOST" in message
    assert "no authentication" in message
    assert uvicorn_calls == []


def test_M8_the_launcher_refuses_a_bad_frontend_origin_and_starts_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], uvicorn_calls: list[Call]
) -> None:
    monkeypatch.setenv("FRONTEND_ORIGIN", "*")
    assert launcher.run() == launcher.EXIT_CONFIG_ERROR
    assert "FRONTEND_ORIGIN" in capsys.readouterr().err
    assert uvicorn_calls == []


def test_S_F6_the_launcher_starts_uvicorn_on_loopback_with_one_worker_and_no_proxy_headers(
    monkeypatch: pytest.MonkeyPatch, uvicorn_calls: list[Call]
) -> None:
    monkeypatch.setenv("APP_PORT", "8123")
    assert launcher.run() == 0
    assert len(uvicorn_calls) == 1
    args, kwargs = uvicorn_calls[0]
    assert kwargs == {
        "host": "127.0.0.1",
        "port": 8123,
        "workers": 1,
        "reload": False,
        "proxy_headers": False,
    }
    application = args[0]
    assert isinstance(application, FastAPI)
    assert loopback_client(application).get("/api/health").status_code == 200


def test_S_F6_uvicorn_environment_variables_do_not_change_what_the_launcher_passes(
    monkeypatch: pytest.MonkeyPatch, uvicorn_calls: list[Call]
) -> None:
    # uvicorn.run() never reads these variables, so this cannot fail today. It would fail if the
    # launcher were ever changed to take its host, port or worker count from the environment.
    monkeypatch.setenv("UVICORN_HOST", "0.0.0.0")
    monkeypatch.setenv("UVICORN_PORT", "9999")
    monkeypatch.setenv("UVICORN_WORKERS", "4")
    monkeypatch.setenv("FORWARDED_ALLOW_IPS", "*")
    assert launcher.run() == 0
    _, kwargs = uvicorn_calls[0]
    assert (kwargs["host"], kwargs["port"], kwargs["workers"]) == ("127.0.0.1", 8000, 1)
    assert kwargs["proxy_headers"] is False


def test_FND14_the_launcher_reads_the_port_from_the_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, uvicorn_calls: list[Call]
) -> None:
    env_file = tmp_path / "test.env"
    env_file.write_text("APP_PORT=8124\n", encoding="utf-8")
    monkeypatch.setattr(config, "ENV_FILE", env_file)
    assert launcher.run() == 0
    assert uvicorn_calls[0][1]["port"] == 8124


# --- The real launcher, in a subprocess ---------------------------------------------------------

_LAUNCH_CODE = (
    "import sys\n"
    "from pathlib import Path\n"
    "from app import config\n"
    "config.ENV_FILE = Path(sys.argv[1])\n"  # a file that does not exist: never the real .env
    "from app.launcher import run\n"
    "sys.exit(run())\n"
)


def _two_free_ports() -> tuple[int, int]:
    """Two different free ports. Both sockets stay open until both numbers are read, so the two
    cannot be the same. The port can still be taken before uvicorn binds it, so the fixture
    retries."""
    with socket.socket() as first, socket.socket() as second:
        first.bind(("127.0.0.1", 0))
        second.bind(("127.0.0.1", 0))
        return int(first.getsockname()[1]), int(second.getsockname()[1])


def _subprocess_environment(**extra: str) -> dict[str, str]:
    """This process's environment without any setting the app reads, plus what the test sets."""
    environment = {name: value for name, value in os.environ.items() if name not in ENV_NAMES}
    environment[config.FORBID_REAL_ENV_VARIABLE] = "1"
    environment.update(extra)
    return environment


def _status(port: int, *, host: str | None = None, headers: dict[str, str] | None = None) -> int:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
    try:
        connection.putrequest("GET", "/api/health", skip_host=True)
        connection.putheader("Host", host if host is not None else f"127.0.0.1:{port}")
        for name, value in (headers or {}).items():
            connection.putheader(name, value)
        connection.endheaders()
        return connection.getresponse().status
    finally:
        connection.close()


def _connection_result(address: str, port: int) -> bool | None:
    """True if the connection was refused, False if it was accepted, None if the attempt proved
    nothing (a timeout, or no route)."""
    try:
        # Windows answers a refused loopback connection after about two seconds, so a shorter
        # timeout would report a refusal as "proved nothing".
        socket.create_connection((address, port), timeout=CONNECT_SECONDS).close()
    except ConnectionRefusedError:
        return True
    except OSError:
        return None
    return False


def _stop(process: subprocess.Popen[bytes]) -> None:
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)


class RunningLauncher:
    def __init__(self, port: int, decoy_port: int) -> None:
        self.port = port
        self.decoy_port = decoy_port


def _wait_until_answering(process: subprocess.Popen[bytes], port: int) -> bool:
    """True once the launcher answers, False if it exited first (for example a port clash)."""
    deadline = time.monotonic() + START_UP_SECONDS
    while process.poll() is None:
        try:
            _status(port)
        except OSError:
            if time.monotonic() > deadline:
                pytest.fail("the launcher did not answer within the start-up time")
            time.sleep(0.1)
        else:
            return True
    return False


@pytest.fixture(scope="module")
def running_launcher(tmp_path_factory: pytest.TempPathFactory) -> Iterator[RunningLauncher]:
    folder = tmp_path_factory.mktemp("launcher")
    last_log = ""
    for attempt in range(START_ATTEMPTS):
        port, decoy_port = _two_free_ports()
        environment = _subprocess_environment(
            APP_PORT=str(port),
            DATA_DIR=str(folder / "data"),
            # What a bypass would use. uvicorn.run() ignores all of these.
            UVICORN_HOST="0.0.0.0",
            UVICORN_PORT=str(decoy_port),
            UVICORN_WORKERS="4",
            FORWARDED_ALLOW_IPS="*",
        )
        error_file = folder / f"err{attempt}.txt"
        with (folder / f"out{attempt}.txt").open("wb") as out, error_file.open("wb") as err:
            process = subprocess.Popen(
                [sys.executable, "-c", _LAUNCH_CODE, str(folder / "no-such-env-file")],
                cwd=BACKEND,
                env=environment,
                stdout=out,
                stderr=err,
            )
            try:
                if _wait_until_answering(process, port):
                    yield RunningLauncher(port, decoy_port)
                    return
            finally:
                _stop(process)
        last_log = error_file.read_text(encoding="utf-8", errors="replace")[-1500:]
    pytest.fail(f"the launcher exited {START_ATTEMPTS} times in a row: {last_log}")


def test_S_F6_the_real_launcher_serves_on_127_0_0_1(running_launcher: RunningLauncher) -> None:
    assert _status(running_launcher.port) == 200
    # The decoy port is what UVICORN_PORT named. uvicorn.run() ignores it; this notes that the
    # launcher did not start a second listener there.
    assert _connection_result("127.0.0.1", running_launcher.decoy_port) is True


def test_S_F6_nothing_listens_on_a_non_loopback_address(
    running_launcher: RunningLauncher,
) -> None:
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        pytest.skip("this machine's name does not resolve, so it has no address to try")
    addresses = sorted(
        {str(info[4][0]) for info in infos if not ipaddress.ip_address(info[4][0]).is_loopback}
    )
    if not addresses:
        pytest.skip("this machine has no non-loopback IPv4 address to try")
    results = [_connection_result(address, running_launcher.port) for address in addresses]
    assert False not in results, "the server accepted a connection on a non-loopback address"
    if all(result is None for result in results):
        pytest.skip("every attempt timed out, which proves nothing about the listener")
    # IPv6 loopback, tried only if this machine really has it (a probe socket can listen on ::1).
    if socket.has_ipv6:
        try:
            with socket.socket(socket.AF_INET6) as probe:
                probe.bind(("::1", 0))
        except OSError:
            return
        assert _connection_result("::1", running_launcher.port) is True


def test_USR05_the_live_server_refuses_a_foreign_host_name(
    running_launcher: RunningLauncher,
) -> None:
    assert _status(running_launcher.port, host="evil.example") == 403
    assert _status(running_launcher.port, host=f"localhost:{running_launcher.port}") == 200


def test_USR05_the_live_server_refuses_a_foreign_origin(
    running_launcher: RunningLauncher,
) -> None:
    assert _status(running_launcher.port, headers={"Origin": "https://evil.example"}) == 403
    assert _status(running_launcher.port, headers={"Origin": "http://localhost:5173"}) == 200


def test_USR05_proxy_headers_are_off_so_x_forwarded_for_changes_nothing(
    running_launcher: RunningLauncher,
) -> None:
    # With proxy headers on, uvicorn would rewrite the client address from this header (it trusts
    # a loopback peer, and FORWARDED_ALLOW_IPS=* trusts everyone), and the guard would refuse it.
    # A 200 shows the header was never applied.
    assert _status(running_launcher.port, headers={"X-Forwarded-For": "203.0.113.5"}) == 200


def test_U3_python_dash_m_app_runs_the_launcher_and_exits_2_on_a_configuration_error() -> None:
    # The tripwire is set and nothing points ENV_FILE elsewhere, so the launcher stops at the real
    # .env without opening it. That proves __main__ calls run() and a ConfigError exits with code 2.
    result = subprocess.run(
        [sys.executable, "-m", "app"],
        cwd=BACKEND,
        env=_subprocess_environment(),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == launcher.EXIT_CONFIG_ERROR
    assert "did not start" in result.stderr
    assert "switched off" in result.stderr
