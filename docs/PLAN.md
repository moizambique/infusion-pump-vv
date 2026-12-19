# Software development and verification plan (IEC 62304-inspired)

> Educational exercise: a lightweight plan that mirrors the structure of a
> real software lifecycle plan. It is not a compliance claim.

## 1. Scope and safety classification
- **Item:** firmware core for a simulated volumetric infusion pump (`include/`, `src/`).
- **Assumed safety class:** C (a failure could contribute to death or serious injury through
  over-infusion). All verification activities below are scaled accordingly.

## 2. Lifecycle activities
| Activity | Where it lives |
| --- | --- |
| Software requirements | `docs/requirements.json` (15 requirements, each linked to hazards) |
| Risk management | `docs/RISK.md` (hazards H-01 to H-07, controls, residual risk) |
| Architecture | Controller (pure logic) / HAL interface / protocol layer / simulated HAL, see README |
| Unit implementation | `src/`, built with `-Wall -Wextra -Wpedantic -Werror` |
| Unit verification | `tests/unit_tests.cpp` (CTest) |
| System verification | `verification/` (pytest drives the device over its text protocol) |
| Traceability | `tools/traceability.py` generates the matrix and fails CI on any gap |

## 3. Verification strategy
1. **Unit tests** for parsing, state transitions, boundary values and the no-overshoot guarantee.
2. **Black-box system tests** through the serial-style protocol, each tagged `@pytest.mark.req("REQ-xxx")`.
3. **Boundary-value analysis** on every limit (300 mmHg, 20% and 5% battery, rate and VTBI limits).
4. **Randomised invariant testing:** 25 seeded random command sequences check that
   motor-on implies RUNNING, delivered volume never exceeds VTBI or decreases, and
   alarm and state always agree.
5. **Static analysis and sanitizers** in CI (cppcheck, AddressSanitizer, UBSan).
6. **Mutation spot-checks:** deliberately break the firmware and confirm the suite fails
   (documented in the README).
7. **Target-representative testing:** the same system suite runs against the firmware compiled for
   Cortex-M4 and executed in the Renode emulator, so target-specific defects (library limits, start-up,
   memory layout) are caught without hardware.

## 4. Configuration management
- Source in Git, changes via pull request, CI must pass before merge.
- Requirements, tests and code are versioned together so the matrix always matches the code.

## 5. Problem resolution
- Defects are raised as GitHub issues, linked to the requirement and hazard affected, and closed
  by a pull request that adds a regression test.

## 6. Tools and SOUP
- **Tools:** GCC/Clang, arm-none-eabi-gcc, CMake, Ninja, Python 3, pytest, Renode, cppcheck, GitHub Actions.
- **SOUP (third-party code in the product):** newlib-nano and libstdc++ (toolchain runtime libraries) on the
  Cortex-M target; the desktop build uses only the C++ standard library.
