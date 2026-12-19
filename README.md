# Infusion Pump Controller: simulated medical device V&V

A hardware-free project that mirrors how medical device software is built and verified:
firmware-style C++ with a hardware abstraction layer, requirements linked to hazards,
a black-box system test suite, an auto-generated traceability matrix, and CI.

> **Educational project.** This is a simulation, not a real medical device, and it makes no
> claim of FDA, IEC 62304 or ISO 14971 compliance. It uses the *structure* of those
> processes to practise requirements-driven verification.

## What it demonstrates

| Skill | Where to look |
| --- | --- |
| Embedded-style C++17 (HAL, state machine, exact integer math, no dynamic allocation in the control path) | `include/pump/`, `src/` |
| Serial-style device protocol (like a UART console) | `src/protocol.cpp`, `src/main.cpp` |
| Requirements and hazard analysis | `docs/requirements.json`, `docs/RISK.md` |
| Lifecycle planning (IEC 62304-inspired) | `docs/PLAN.md` |
| Unit tests (C++, no dependencies) | `tests/unit_tests.cpp` |
| Black-box system verification in Python (pytest) | `verification/` |
| Requirement-to-test traceability, enforced | `tools/traceability.py` |
| Test-suite quality via mutation spot-checks | `tools/mutation_check.py` |
| CI with sanitizers and static analysis | `.github/workflows/ci.yml` |

## Architecture

```
 pytest (verification/)  --text lines-->  pump_cli  --> handle_command()  (protocol layer)
                                                              |
                                                       Controller          pure logic: state machine,
                                                              |             alarms, delivery accounting
                                                         IHal interface
                                                              |
                                                       SimHal              simulated pressure, air, battery, motor
                                                                           with fault-injection setters
```

The controller only talks to `IHal`. On real hardware you would implement `IHal` over ADC,
GPIO and a motor driver; here `SimHal` lets tests inject occlusions, air bubbles and low
batteries on demand.

## Safety design choices

- **Exact arithmetic.** Rates are stored in 0.1 mL/h and volumes in 0.1 mL. Delivery is
  tracked as `rate x seconds` in an integer accumulator, so there is no floating-point drift.
- **Cannot overshoot.** Each tick delivers `min(rate, remaining)`, so delivered volume never
  exceeds the programmed VTBI.
- **Faults before delivery.** Safety checks run before any volume is added in a tick.
- **Fail-safe.** The motor is on only in the `RUNNING` state. Every alarm turns it off first.
- **No automatic restart.** An alarm needs `ACK` (cause cleared) then an explicit `RESUME`.

## Quick start

Requires a C++17 compiler, CMake, Ninja (or Make) and Python 3.10+.

```bash
pip install -r requirements-dev.txt
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release   # omit -G Ninja on Linux/macOS if you prefer Make
cmake --build build

ctest --test-dir build --output-on-failure   # C++ unit tests
python -m pytest                              # system verification (writes build/verification_results.json)
python tools/traceability.py                  # traceability matrix, exits 1 on any gap
python tools/mutation_check.py                # inject 10 bugs, confirm the tests catch them
```

Try the device by hand:

```bash
./build/pump_cli        # build\pump_cli.exe on Windows
SET RATE 60.0
SET VTBI 1.0
START
TICK 30
STATUS                  # STATE=RUNNING RATE=60.0 VTBI=1.0 DELIVERED=0.50 ALARM=NONE ...
SIM PRESSURE 400        # inject an occlusion
TICK
STATUS                  # STATE=ALARM ALARM=OCCLUSION MOTOR=OFF
```

### Protocol

| Command | Effect |
| --- | --- |
| `SET RATE <mL/h>` / `SET VTBI <mL>` | Program therapy (one decimal place) |
| `START` / `PAUSE` / `RESUME` / `STOP` / `ACK` | Therapy control |
| `TICK [seconds]` | Advance simulated time (1 to 86400 s) |
| `SIM PRESSURE <mmHg>` / `SIM AIR <0/1>` / `SIM BATT <0-100>` | Fault injection |
| `STATUS` | One-line device status |

Errors return `ERR <REASON>` and never change device state.

## Results

- 12 C++ unit tests and 103 system test cases, all passing
- 15 of 15 requirements verified (see the generated matrix in CI)
- 10 of 10 injected bugs detected by the mutation spot-check
- Built with `-Wall -Wextra -Wpedantic -Werror`; CI also runs AddressSanitizer, UBSan and cppcheck

## Roadmap

- Drug library with hard and soft dose limits (addresses residual risk on H-07)
- Sensor self-test and redundant sensing
- Run the same firmware core on an emulated STM32 with Renode, still with no hardware
- Event log with timestamps and a replay tool
