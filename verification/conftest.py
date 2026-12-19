from __future__ import annotations

import json
import os
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))

from device import Device  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
_results: list[dict] = []


def _find_cli() -> pathlib.Path:
    override = os.environ.get("PUMP_CLI")
    if override:
        return pathlib.Path(override)
    for name in ("pump_cli.exe", "pump_cli"):
        candidate = ROOT / "build" / name
        if candidate.exists():
            return candidate
    pytest.exit("pump_cli not found: build it first (see README) or set PUMP_CLI", returncode=2)


@pytest.fixture(scope="session")
def cli_path() -> pathlib.Path:
    return _find_cli()


@pytest.fixture
def dev(cli_path):
    device = Device(cli_path)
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
    out = ROOT / "build" / "verification_results.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(_results, indent=2), encoding="utf-8")
