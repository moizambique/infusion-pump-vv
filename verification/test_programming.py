"""Programming, start conditions, completion and accuracy."""
import pytest

from device import start_infusion


@pytest.mark.req("REQ-001")
@pytest.mark.parametrize("value", ["0.1", "1", "60.0", "999.9"])
def test_rate_accepts_valid_values(dev, value):
    assert dev.send(f"SET RATE {value}") == "OK"


@pytest.mark.req("REQ-001")
@pytest.mark.parametrize(
    "value,error",
    [("0", "ERR RANGE"), ("0.0", "ERR RANGE"), ("1000", "ERR RANGE"), ("1000.0", "ERR RANGE"),
     ("1.55", "ERR FORMAT"), ("-5", "ERR FORMAT"), ("abc", "ERR FORMAT"), ("1e2", "ERR FORMAT")],
)
def test_rate_rejects_invalid_values(dev, value, error):
    assert dev.send(f"SET RATE {value}") == error
    assert dev.status().rate is None


@pytest.mark.req("REQ-003")
@pytest.mark.parametrize("value", ["0.1", "5", "100.0", "9999.0"])
def test_vtbi_accepts_valid_values(dev, value):
    assert dev.send(f"SET VTBI {value}") == "OK"


@pytest.mark.req("REQ-003")
@pytest.mark.parametrize(
    "value,error",
    [("0", "ERR RANGE"), ("9999.1", "ERR RANGE"), ("10000", "ERR RANGE"), ("2.25", "ERR FORMAT"), ("x", "ERR FORMAT")],
)
def test_vtbi_rejects_invalid_values(dev, value, error):
    assert dev.send(f"SET VTBI {value}") == error


@pytest.mark.req("REQ-002")
def test_start_refused_until_fully_programmed(dev):
    assert dev.send("START") == "ERR NOT_ALLOWED"
    dev.ok("SET RATE 60.0")
    assert dev.send("START") == "ERR NOT_ALLOWED"
    assert dev.status().state == "IDLE"
    dev.ok("SET VTBI 10.0")
    assert dev.status().state == "READY"
    dev.ok("START")
    assert dev.status().state == "RUNNING"


@pytest.mark.req("REQ-002", "REQ-013")
def test_no_delivery_before_start(dev):
    dev.ok("SET RATE 60.0")
    dev.ok("SET VTBI 10.0")
    dev.ok("TICK 120")
    status = dev.status()
    assert status.state == "READY"
    assert status.delivered == 0.0
    assert not status.motor


@pytest.mark.req("REQ-004")
def test_completes_exactly_at_vtbi(dev):
    start_infusion(dev, rate="60.0", vtbi="1.0")  # 1 mL/min, 1 mL target
    dev.ok("TICK 59")
    assert dev.status().state == "RUNNING"
    dev.ok("TICK 1")
    status = dev.status()
    assert status.state == "COMPLETE"
    assert status.delivered == 1.0
    assert not status.motor


@pytest.mark.req("REQ-004")
@pytest.mark.parametrize("rate,vtbi", [("999.9", "0.5"), ("999.9", "0.1"), ("0.1", "0.1"), ("123.4", "7.7")])
def test_never_overdelivers_even_when_ticking_past_completion(dev, rate, vtbi):
    start_infusion(dev, rate=rate, vtbi=vtbi)
    dev.ok("TICK 86400")
    status = dev.status()
    assert status.state == "COMPLETE"
    assert status.delivered == float(vtbi)


@pytest.mark.req("REQ-012")
@pytest.mark.parametrize("rate,seconds,expected_ml", [("120.0", 600, 20.0), ("30.0", 3600, 30.0), ("0.5", 7200, 1.0)])
def test_delivery_accuracy(dev, rate, seconds, expected_ml):
    start_infusion(dev, rate=rate, vtbi="9999.0")
    dev.ok(f"TICK {seconds}")
    delivered = dev.status().delivered
    assert delivered == pytest.approx(expected_ml, rel=0.05)
    assert delivered == pytest.approx(expected_ml, abs=0.01)  # exact in simulation


@pytest.mark.req("REQ-009", "REQ-012")
def test_pause_and_resume_keep_volume(dev):
    start_infusion(dev, rate="60.0", vtbi="100.0")
    dev.ok("TICK 30")
    dev.ok("PAUSE")
    paused = dev.status()
    assert paused.state == "PAUSED" and not paused.motor and paused.delivered == 0.5
    dev.ok("TICK 500")
    assert dev.status().delivered == 0.5  # nothing delivered while paused
    dev.ok("RESUME")
    dev.ok("TICK 30")
    assert dev.status().delivered == 1.0


@pytest.mark.req("REQ-009")
def test_pause_and_resume_only_in_valid_states(dev):
    assert dev.send("PAUSE") == "ERR NOT_ALLOWED"
    assert dev.send("RESUME") == "ERR NOT_ALLOWED"
    start_infusion(dev)
    assert dev.send("RESUME") == "ERR NOT_ALLOWED"


@pytest.mark.req("REQ-010")
def test_settings_locked_while_running(dev):
    start_infusion(dev, rate="60.0", vtbi="100.0")
    assert dev.send("SET RATE 500.0") == "ERR NOT_ALLOWED"
    assert dev.send("SET VTBI 5.0") == "ERR NOT_ALLOWED"
    status = dev.status()
    assert status.rate == 60.0 and status.vtbi == 100.0


@pytest.mark.req("REQ-010")
def test_settings_changeable_when_paused_but_not_below_delivered(dev):
    start_infusion(dev, rate="60.0", vtbi="1.0")
    dev.ok("TICK 30")  # 0.5 mL delivered
    dev.ok("PAUSE")
    assert dev.send("SET VTBI 0.5") == "ERR VTBI_BELOW_DELIVERED"
    assert dev.send("SET VTBI 0.4") == "ERR VTBI_BELOW_DELIVERED"
    assert dev.send("SET VTBI 0.6") == "OK"
    assert dev.send("SET RATE 120.0") == "OK"


@pytest.mark.req("REQ-015")
def test_stop_clears_therapy(dev):
    start_infusion(dev, rate="60.0", vtbi="100.0")
    dev.ok("TICK 45")
    dev.ok("STOP")
    status = dev.status()
    assert status.state == "IDLE"
    assert status.rate is None and status.vtbi is None
    assert status.delivered == 0.0 and not status.motor
    assert dev.send("STOP") == "ERR NOT_ALLOWED"
