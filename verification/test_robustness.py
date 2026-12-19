"""Malformed input and randomised state-machine invariants."""
import random

import pytest

from device import start_infusion

POWER_ON = "STATE=IDLE RATE=- VTBI=- DELIVERED=0.00 ALARM=NONE WARN=NONE BATT=100 MOTOR=OFF"


def test_sim_reset_restores_power_on_state(dev):
    """Harness hook, not a device requirement: lets one device instance serve many tests."""
    start_infusion(dev, rate="60.0", vtbi="100.0")
    dev.ok("SIM PRESSURE 400")
    dev.ok("SIM BATT 3")
    dev.ok("TICK 5")
    dev.ok("SIM RESET")
    assert dev.status().raw == POWER_ON


GARBAGE = [
    "", "   ", "FLY", "START NOW", "SET", "SET RATE", "SET RATE 1 2", "SET SPEED 5", "SET RATE ten",
    "TICK -1", "TICK 0", "TICK 999999", "TICK x", "SIM", "SIM PRESSURE", "SIM PRESSURE -1",
    "SIM AIR 2", "SIM BATT 101", "SIM WIND 3", "A" * 200, "\t", "STATUS EXTRA",
]


@pytest.mark.req("REQ-011")
@pytest.mark.parametrize("line", GARBAGE)
def test_garbage_is_rejected_without_changing_state(dev, line):
    start_infusion(dev, rate="60.0", vtbi="100.0")
    dev.ok("TICK 5")
    before = dev.status().raw
    assert dev.send(line).startswith("ERR"), f"{line!r} was not rejected"
    assert dev.status().raw == before


@pytest.mark.req("REQ-011")
def test_commands_are_case_insensitive(dev):
    assert dev.send("set rate 60.0") == "OK"
    assert dev.send("Set Vtbi 10") == "OK"
    assert dev.send("start") == "OK"


COMMANDS = [
    "SET RATE 10.0", "SET RATE 999.9", "SET RATE 0.1", "SET VTBI 0.5", "SET VTBI 5", "SET VTBI 100",
    "START", "PAUSE", "RESUME", "STOP", "ACK", "TICK", "TICK 7", "TICK 100",
    "SIM PRESSURE 0", "SIM PRESSURE 400", "SIM AIR 0", "SIM AIR 1",
    "SIM BATT 100", "SIM BATT 15", "SIM BATT 3", "STATUS", "nonsense", "SET RATE -1",
]


@pytest.mark.req("REQ-004", "REQ-011", "REQ-013")
@pytest.mark.parametrize("seed", range(25))
def test_random_command_sequences_never_break_invariants(dev, seed):
    rng = random.Random(seed)
    previous_delivered = 0.0
    for step in range(120):
        command = rng.choice(COMMANDS)
        response = dev.send(command)
        status = dev.status()
        where = f"seed={seed} step={step} cmd={command!r} resp={response!r} status={status.raw}"

        assert status.motor == (status.state == "RUNNING"), f"motor/state mismatch: {where}"
        if status.vtbi is not None:
            assert status.delivered <= status.vtbi + 1e-9, f"over-delivery: {where}"
        if command == "STOP" and response == "OK":
            previous_delivered = 0.0
        assert status.delivered >= previous_delivered, f"delivered volume went down: {where}"
        previous_delivered = status.delivered
        assert (status.alarm != "NONE") == (status.state == "ALARM"), f"alarm/state mismatch: {where}"
