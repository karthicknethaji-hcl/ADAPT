"""Stories: U3 and S-F6 (USR-05, FND-14, FND-15), R1 (REF-02, REF-06): the preflight before a demo.
It prints states, never the API key; it fails on a port open to the network, an unreadable data
folder, a reference file that is not the recorded one, or a load that was not clean. Everything is
synthetic; no test reaches the network or the real data folder."""

import hashlib
import json
from pathlib import Path

import pytest

from app import preflight
from app.preflight import Check
from loaders.reference_manifest import Manifest
from tests.backend.helpers import make_settings


def test_U3_a_backend_set_to_listen_elsewhere_fails_the_loopback_check() -> None:
    settings = make_settings()
    assert preflight.check_loopback_setting(settings).status == "PASS"
    object.__setattr__(settings, "app_host", "0.0.0.0")  # a Settings object refuses it at load
    check = preflight.check_loopback_setting(settings)
    assert check.status == "FAIL" and "0.0.0.0" in check.detail


def test_U3_a_port_that_answers_on_a_network_address_fails() -> None:
    settings = make_settings()
    check = preflight.check_backend_reach(
        settings,
        addresses=lambda: ["10.0.0.7"],
        connects=lambda address, port, timeout: True,  # everything answers
    )
    assert check.status == "FAIL" and "10.0.0.7" in check.detail


def test_U3_a_backend_that_answers_on_loopback_only_passes() -> None:
    settings = make_settings()
    check = preflight.check_backend_reach(
        settings,
        addresses=lambda: ["10.0.0.7"],
        connects=lambda address, port, timeout: address == "127.0.0.1",
        fetch=lambda url: 200,
    )
    assert check.status == "PASS"


def test_U3_a_backend_that_is_not_running_is_skipped_not_failed() -> None:
    check = preflight.check_backend_reach(
        make_settings(), connects=lambda address, port, timeout: False
    )
    assert check.status == "SKIP"


def test_S_F6_the_data_folder_is_written_to_and_left_clean(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    check = preflight.check_data_folder(tmp_path / "data")
    assert check.status == "PASS"
    assert list((tmp_path / "data").iterdir()) == []  # the probe file is removed


def test_S_F6_a_data_path_that_is_a_file_fails(tmp_path: Path) -> None:
    blocker = tmp_path / "data"
    blocker.write_text("not a folder", encoding="utf-8")
    assert preflight.check_data_folder(blocker).status == "FAIL"


def _reference(
    tmp_path: Path, *, state: str = "loaded", ok: bool = True
) -> tuple[Path, Path, Manifest]:
    demo = tmp_path / "demo"
    demo.mkdir()
    manifest = Manifest(file_name="ref.html", file_sha256=hashlib.sha256(b"abc").hexdigest())
    (demo / "ref.html").write_bytes(b"abc")
    folder = tmp_path / "data" / "initiatives" / manifest.initiative_id
    folder.mkdir(parents=True)
    load = {"state": state, "problems": [], "checks": [{"name": "n", "ok": ok}]}
    (folder / "initiative.json").write_text(json.dumps({"load": load}), encoding="utf-8")
    return tmp_path / "data", demo, manifest


def test_R1_a_clean_load_of_the_recorded_file_passes(tmp_path: Path) -> None:
    data, demo, manifest = _reference(tmp_path)
    assert [c.status for c in preflight.check_reference(data, demo, manifest)] == ["PASS", "PASS"]


def test_R1_REF02_a_file_that_is_not_the_recorded_one_fails(tmp_path: Path) -> None:
    data, demo, manifest = _reference(tmp_path)
    (demo / "ref.html").write_bytes(b"changed")
    first = preflight.check_reference(data, demo, manifest)[0]
    assert first.status == "FAIL" and "SHA-256" in first.detail


def test_R1_REF06_a_failed_count_check_fails_the_load(tmp_path: Path) -> None:
    data, demo, manifest = _reference(tmp_path, ok=False)
    load = preflight.check_reference(data, demo, manifest)[1]
    assert load.status == "FAIL" and "1 failed count check" in load.detail


def test_R1_a_missing_load_record_fails_it_was_not_loaded(tmp_path: Path) -> None:
    data, demo, manifest = _reference(tmp_path)
    (data / "initiatives" / manifest.initiative_id / "initiative.json").unlink()
    assert preflight.check_reference(data, demo, manifest)[1].status == "FAIL"


def test_the_switches_line_never_holds_the_key() -> None:
    settings = make_settings(anthropic_api_key="sk-ant-planted-secret-value")
    check = preflight.check_switches(settings)
    assert "sk-ant" not in check.detail and "present" in check.detail


def test_the_call_is_skipped_when_live_ai_is_off_or_on_request() -> None:
    off = make_settings(live_ai_enabled=False)
    assert preflight.check_authenticated_call(off, skip=False).status == "SKIP"
    on = make_settings(live_ai_enabled=True)
    assert preflight.check_authenticated_call(on, skip=True).status == "SKIP"


def test_main_exit_code_is_1_when_a_check_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(preflight, "load_settings", lambda env: make_settings())
    monkeypatch.setattr(
        preflight, "run_all", lambda settings, no_call=False: [Check("x", "FAIL", "boom")]
    )
    assert preflight.main(["--no-call"]) == 1
    monkeypatch.setattr(
        preflight, "run_all", lambda settings, no_call=False: [Check("x", "SKIP", "later")]
    )
    assert preflight.main(["--no-call"]) == 0


def test_S_F6_a_missing_data_folder_fails_and_is_never_made(tmp_path: Path) -> None:
    check = preflight.check_data_folder(tmp_path / "typo")
    assert check.status == "FAIL" and "no such folder" in check.detail
    assert not (tmp_path / "typo").exists()


def test_S_F6_the_override_note_names_an_existing_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "b").mkdir()
    monkeypatch.setenv("DATA_DIR_OVERRIDE", str(tmp_path / "b"))
    assert "DATA_DIR_OVERRIDE" in preflight.check_data_folder(tmp_path / "b").detail


def test_S_F6_a_data_dir_variable_the_app_ignores_is_warned_about(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = make_settings(data_dir=tmp_path / "real")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "other"))
    check = preflight.check_data_dir_variable(settings)
    assert check is not None and check.status == "WARN"
    assert "DATA_DIR_OVERRIDE" in check.detail and "other" in check.detail
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "real"))
    assert preflight.check_data_dir_variable(settings) is None  # it names the folder in use
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "other"))
    monkeypatch.setenv("DATA_DIR_OVERRIDE", str(tmp_path / "x"))
    assert (
        preflight.check_data_dir_variable(settings) is None
    )  # the override is the way: no warning


def test_AIS13_a_failed_call_says_why_and_never_shows_a_key() -> None:
    settings = make_settings(live_ai_enabled=True)

    def failing(_settings: object, lines: list[str]) -> bool:
        lines += ["Step 2 of 5", "  the API refused the key sk-ant-planted-secret-value (HTTP 401)"]
        return False

    check = preflight.check_authenticated_call(settings, skip=False, runner=failing)
    assert check.status == "FAIL" and "HTTP 401" in check.detail
    assert "sk-ant" not in check.detail and "[key]" in check.detail


def test_AIS13_a_passing_call_is_a_pass() -> None:
    settings = make_settings(live_ai_enabled=True)
    check = preflight.check_authenticated_call(settings, skip=False, runner=lambda s, lines: True)
    assert check.status == "PASS"


def test_U3_the_loopback_status_is_read_over_a_plain_socket() -> None:
    import socket
    import threading

    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    seen: list[bytes] = []

    def serve() -> None:
        connection, _ = server.accept()
        seen.append(connection.recv(1024))
        connection.sendall(b"HTTP/1.0 200 OK" + bytes([13, 10, 13, 10]))
        connection.close()

    thread = threading.Thread(target=serve)
    thread.start()
    assert preflight._http_status(f"http://127.0.0.1:{port}/api/initiatives") == 200  # noqa: SLF001
    thread.join()
    server.close()
    assert seen[0].startswith(b"GET /api/initiatives HTTP/1.0")
