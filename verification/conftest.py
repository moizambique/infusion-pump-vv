"""Fixtures. Select the device under test with the PUMP_TARGET environment variable:

  PUMP_TARGET=host     (default) the desktop build, a fresh process per test
  PUMP_TARGET=renode   the Cortex-M firmware emulated in Renode, booted once per session
                       and returned to its power-on state with SIM RESET before each test

Other variables: PUMP_CLI (desktop binary), PUMP_ELF (firmware image), RENODE (renode executable).
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))

from device import Device, SocketTransport, SubprocessTransport  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
_results: list[dict] = []


def _target() -> str:
    return os.environ.get("PUMP_TARGET", "host").lower()


def _find_cli() -> pathlib.Path:
    override = os.environ.get("PUMP_CLI")
    if override:
        return pathlib.Path(override)
    for name in ("pump_cli.exe", "pump_cli"):
        candidate = ROOT / "build" / name
        if candidate.exists():
            return candidate
    pytest.exit("pump_cli not found: build it first (see README) or set PUMP_CLI", returncode=2)


def _find_renode() -> str:
    for candidate in (os.environ.get("RENODE"), shutil.which("renode"), "C:/Program Files/Renode/bin/Renode.exe"):
        if candidate and pathlib.Path(candidate).exists():
            return candidate
    pytest.exit("Renode not found: install it or set RENODE", returncode=2)


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def emulated_uart_port():
    """Boot the firmware in Renode once and return the TCP port bridged to its UART."""
    elf = pathlib.Path(os.environ.get("PUMP_ELF", ROOT / "build-arm" / "pump_fw.elf"))
    if not elf.exists():
        pytest.exit(f"firmware image not found: {elf} (build it first, see README)", returncode=2)
    uart_port, monitor_port = _free_port(), _free_port()
    script = f"$elf=@{elf.as_posix()}; $port={uart_port}; include @{(ROOT / 'renode' / 'pump.resc').as_posix()}"
    proc = subprocess.Popen(
        [_find_renode(), "--disable-xwt", "--plain", "--hide-log", "-P", str(monitor_port), "-e", script],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        yield uart_port
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()


@pytest.fixture(scope="session")
def _shared_transport(request):
    transport = SocketTransport(request.getfixturevalue("emulated_uart_port"))
    yield transport
    transport.close()


@pytest.fixture
def dev(request):
    if _target() == "renode":
        device = Device(request.getfixturevalue("_shared_transport"))
        device.ok("SIM RESET")  # power-on state for every test
        yield device
    else:
        device = Device(SubprocessTransport(_find_cli()))
        yield device
        device.close()


# --- requirement traceability -------------------------------------------------

def pytest_configure(config):
    config.addinivalue_line("markers", "req(*ids): requirement IDs this test verifies")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        reqs = [arg for mark in item.iter_markers(name="req") for arg in mark.args]
        _results.append({"test": item.nodeid, "outcome": report.outcome, "requirements": reqs})


def pytest_sessionfinish(session, exitstatus):
    name = "verification_results_renode.json" if _target() == "renode" else "verification_results.json"
    out = ROOT / "build" / name
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(_results, indent=2), encoding="utf-8")
