"""Test harness that talks to the simulated pump over a serial-style text protocol."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Status:
    state: str
    rate: float | None
    vtbi: float | None
    delivered: float
    alarm: str
    warn: str
    batt: int
    motor: bool
    raw: str


def parse_status(line: str) -> Status:
    fields = dict(tok.split("=", 1) for tok in line.split())

    def number(v: str) -> float | None:
        return None if v == "-" else float(v)

    return Status(
        state=fields["STATE"],
        rate=number(fields["RATE"]),
        vtbi=number(fields["VTBI"]),
        delivered=float(fields["DELIVERED"]),
        alarm=fields["ALARM"],
        warn=fields["WARN"],
        batt=int(fields["BATT"]),
        motor=fields["MOTOR"] == "ON",
        raw=line,
    )


class Device:
    """One running instance of the device under test."""

    def __init__(self, exe: Path):
        self._proc = subprocess.Popen(
            [str(exe)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        banner = self._proc.stdout.readline().strip()
        assert banner.startswith("PUMP-SIM"), f"unexpected banner: {banner!r}"

    def send(self, command: str) -> str:
        self._proc.stdin.write(command + "\n")
        self._proc.stdin.flush()
        response = self._proc.stdout.readline()
        if response == "":
            raise RuntimeError(f"device exited while handling {command!r}: {self._proc.stderr.read()}")
        return response.rstrip("\r\n")

    def ok(self, command: str) -> None:
        response = self.send(command)
        assert response == "OK", f"{command!r} -> {response!r}"

    def status(self) -> Status:
        return parse_status(self.send("STATUS"))

    def close(self) -> None:
        try:
            self._proc.stdin.write("QUIT\n")
            self._proc.stdin.flush()
            self._proc.wait(timeout=5)
        except Exception:
            self._proc.kill()
        finally:
            for stream in (self._proc.stdin, self._proc.stdout, self._proc.stderr):
                if stream:
                    stream.close()


def start_infusion(dev: Device, rate: str = "60.0", vtbi: str = "100.0") -> None:
    """Program and start an infusion. 60.0 mL/h delivers exactly 1 mL per 60 s."""
    dev.ok(f"SET RATE {rate}")
    dev.ok(f"SET VTBI {vtbi}")
    dev.ok("START")
