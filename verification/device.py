"""Test harness that talks to the pump over a serial-style text protocol.

Two interchangeable transports reach the same firmware logic:
  * SubprocessTransport: the desktop build (pump_cli) over stdin/stdout
  * SocketTransport:     the Cortex-M firmware emulated in Renode, over a TCP-bridged UART
"""
from __future__ import annotations

import socket
import subprocess
import time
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


class SubprocessTransport:
    """The desktop build: one process per device instance."""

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


class SocketTransport:
    """A device UART exposed on a TCP port (Renode's socket terminal)."""

    def __init__(self, port: int, boot_timeout: float = 60.0, io_timeout: float = 10.0):
        self._buf = b""
        self._io_timeout = io_timeout
        deadline = time.monotonic() + boot_timeout
        self._sock = None
        while self._sock is None:
            try:
                self._sock = socket.create_connection(("127.0.0.1", port), timeout=2)
            except OSError:
                if time.monotonic() > deadline:
                    raise TimeoutError(f"nothing listening on UART port {port}")
                time.sleep(0.25)
        self._sync(deadline)

    def _readline(self, timeout: float) -> str | None:
        end = time.monotonic() + timeout
        while b"\n" not in self._buf:
            remaining = end - time.monotonic()
            if remaining <= 0:
                return None
            self._sock.settimeout(remaining)
            try:
                chunk = self._sock.recv(256)
            except socket.timeout:
                return None
            if not chunk:
                raise RuntimeError("UART connection closed")
            self._buf += chunk
        line, _, self._buf = self._buf.partition(b"\n")
        return line.decode("ascii", "replace").rstrip("\r")

    def _sync(self, deadline: float) -> None:
        # Bytes sent before the firmware has initialised its UART are dropped, so probe
        # until the device answers, then flush any queued replies with a marker command.
        while True:
            self._sock.sendall(b"STATUS\n")
            line = self._readline(1.0)
            if line is not None and line.startswith("STATE="):
                break
            if time.monotonic() > deadline:
                raise TimeoutError("firmware did not answer on the UART")
        self._sock.sendall(b"SIM RESET\n")
        while True:
            line = self._readline(self._io_timeout)
            if line is None:
                raise TimeoutError("no reply to SIM RESET during sync")
            if line == "OK":
                return

    def send(self, command: str) -> str:
        self._sock.sendall(command.encode("ascii") + b"\n")
        line = self._readline(self._io_timeout)
        if line is None:
            raise TimeoutError(f"no response to {command!r}")
        return line

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass


class Device:
    """One device under test, reached through a transport."""

    def __init__(self, transport):
        self._transport = transport

    def send(self, command: str) -> str:
        return self._transport.send(command)

    def ok(self, command: str) -> None:
        response = self.send(command)
        assert response == "OK", f"{command!r} -> {response!r}"

    def status(self) -> Status:
        return parse_status(self.send("STATUS"))

    def close(self) -> None:
        self._transport.close()


def start_infusion(dev: Device, rate: str = "60.0", vtbi: str = "100.0") -> None:
    """Program and start an infusion. 60.0 mL/h delivers exactly 1 mL per 60 s."""
    dev.ok(f"SET RATE {rate}")
    dev.ok(f"SET VTBI {vtbi}")
    dev.ok("START")
