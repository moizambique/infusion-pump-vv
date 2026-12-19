"""Fault detection, alarm handling and fail-safe behaviour."""
import pytest

from device import start_infusion


@pytest.fixture
def running(dev):
    start_infusion(dev, rate="60.0", vtbi="100.0")
    dev.ok("TICK 10")
    return dev


@pytest.mark.req("REQ-005", "REQ-013")
def test_occlusion_stops_within_one_tick_without_delivering(running):
    before = running.status().delivered
    running.ok("SIM PRESSURE 301")
    running.ok("TICK 1")
    status = running.status()
    assert status.state == "ALARM" and status.alarm == "OCCLUSION"
    assert not status.motor
    assert status.delivered == before  # no volume delivered in the faulted tick


@pytest.mark.req("REQ-005")
def test_pressure_at_threshold_does_not_alarm(running):
    running.ok("SIM PRESSURE 300")
    running.ok("TICK 5")
    assert running.status().state == "RUNNING"


@pytest.mark.req("REQ-006", "REQ-013")
def test_air_in_line_stops_delivery(running):
    before = running.status().delivered
    running.ok("SIM AIR 1")
    running.ok("TICK 1")
    status = running.status()
    assert status.state == "ALARM" and status.alarm == "AIR_IN_LINE"
    assert not status.motor and status.delivered == before


@pytest.mark.req("REQ-006")
def test_air_takes_priority_over_occlusion(running):
    running.ok("SIM PRESSURE 400")
    running.ok("SIM AIR 1")
    running.ok("TICK 1")
    assert running.status().alarm == "AIR_IN_LINE"


@pytest.mark.req("REQ-007")
@pytest.mark.parametrize("battery,warn", [(100, "NONE"), (20, "NONE"), (19, "BATTERY_LOW"), (5, "BATTERY_LOW")])
def test_battery_low_warning_does_not_stop_delivery(running, battery, warn):
    running.ok(f"SIM BATT {battery}")
    before = running.status().delivered
    running.ok("TICK 10")
    status = running.status()
    assert status.warn == warn
    assert status.state == "RUNNING"
    assert status.delivered > before


@pytest.mark.req("REQ-007", "REQ-013")
@pytest.mark.parametrize("battery", [4, 1, 0])
def test_battery_critical_stops_delivery(running, battery):
    before = running.status().delivered
    running.ok(f"SIM BATT {battery}")
    running.ok("TICK 1")
    status = running.status()
    assert status.state == "ALARM" and status.alarm == "BATTERY_CRITICAL"
    assert not status.motor and status.delivered == before


@pytest.mark.req("REQ-008")
def test_ack_refused_while_cause_active(running):
    running.ok("SIM PRESSURE 400")
    running.ok("TICK 1")
    assert running.send("ACK") == "ERR CAUSE_ACTIVE"
    assert running.status().state == "ALARM"


@pytest.mark.req("REQ-008", "REQ-013")
def test_ack_does_not_restart_delivery(running):
    running.ok("SIM PRESSURE 400")
    running.ok("TICK 1")
    running.ok("SIM PRESSURE 0")
    running.ok("ACK")
    status = running.status()
    assert status.state == "PAUSED" and status.alarm == "NONE" and not status.motor
    delivered = status.delivered
    running.ok("TICK 60")
    assert running.status().delivered == delivered  # still nothing until RESUME
    running.ok("RESUME")
    running.ok("TICK 10")
    assert running.status().delivered > delivered


@pytest.mark.req("REQ-008")
def test_ack_outside_alarm_is_refused(dev):
    assert dev.send("ACK") == "ERR NOT_ALLOWED"


@pytest.mark.req("REQ-013")
def test_no_delivery_while_in_alarm(running):
    running.ok("SIM AIR 1")
    running.ok("TICK 1")
    delivered = running.status().delivered
    running.ok("TICK 3600")
    status = running.status()
    assert status.delivered == delivered and not status.motor


@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("fault", ["SIM AIR 1", "SIM PRESSURE 301", "SIM BATT 4"])
def test_start_refused_while_fault_present(dev, fault):
    dev.ok("SET RATE 60.0")
    dev.ok("SET VTBI 10.0")
    dev.ok(fault)
    assert dev.send("START") == "ERR PRECONDITION"
    status = dev.status()
    assert status.state == "READY" and not status.motor


@pytest.mark.req("REQ-014")
def test_resume_refused_while_fault_present(running):
    running.ok("PAUSE")
    running.ok("SIM AIR 1")
    assert running.send("RESUME") == "ERR PRECONDITION"
    assert running.status().state == "PAUSED"
