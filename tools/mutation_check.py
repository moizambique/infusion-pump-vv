#!/usr/bin/env python3
"""Mutation spot-check: prove the test suites actually catch bugs.

Copies the project to a temp dir, injects one deliberate bug at a time into the
firmware, rebuilds, and runs the unit and system tests. A mutant is "killed" when
at least one test fails. Any surviving mutant means a gap in the tests.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# (description, file, old text, new text)
MUTANTS = [
    ("occlusion threshold off by one (> becomes >=)", "src/controller.cpp",
     "hal_.pressure_mmhg() > kOcclusionThresholdMmHg", "hal_.pressure_mmhg() >= kOcclusionThresholdMmHg"),
    ("battery critical boundary (< becomes <=)", "src/controller.cpp",
     "hal_.battery_pct() < kBatteryCriticalPct", "hal_.battery_pct() <= kBatteryCriticalPct"),
    ("battery low boundary (< becomes <=)", "src/controller.cpp",
     "hal_.battery_pct() < kBatteryLowPct", "hal_.battery_pct() <= kBatteryLowPct"),
    ("delivery can overshoot VTBI (clamp removed)", "src/controller.cpp",
     "acc_ += std::min<std::int64_t>(rate_, remaining);", "acc_ += rate_; (void)remaining;"),
    ("ACK ignores whether the cause is cleared", "src/controller.cpp",
     "if (active_fault() != Alarm::None) return Result::ErrCauseActive;", ""),
    ("ACK restarts delivery by itself", "src/controller.cpp",
     "state_ = State::Paused;  // never restarts", "state_ = State::Running;  // never restarts"),
    ("START allowed while a fault is present", "src/controller.cpp",
     "    if (active_fault() != Alarm::None) return Result::ErrPrecondition;\n    state_ = State::Running;\n    hal_.set_motor(true);\n    return Result::Ok;\n}\n\nResult Controller::pause()",
     "    state_ = State::Running;\n    hal_.set_motor(true);\n    return Result::Ok;\n}\n\nResult Controller::pause()"),
    ("motor left on when an alarm is raised", "src/controller.cpp",
     "hal_.set_motor(false);  // fail-safe", "(void)0;  // fail-safe"),
    ("VTBI equal to delivered volume accepted", "src/controller.cpp",
     "* kAccPerDml <= acc_", "* kAccPerDml < acc_"),
    ("rate can be changed while running", "src/controller.cpp",
     "Result Controller::set_rate(int rate_dmlh) {\n    if (state_ != State::Idle && state_ != State::Ready && state_ != State::Paused) {",
     "Result Controller::set_rate(int rate_dmlh) {\n    if (false) {"),
]


def run(cmd: list[str], cwd: Path) -> int:
    return subprocess.run(cmd, cwd=cwd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode


def main() -> int:
    survivors = []
    with tempfile.TemporaryDirectory() as tmp:
        for index, (desc, rel, old, new) in enumerate(MUTANTS, 1):
            work = Path(tmp) / f"m{index}"
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns("build", ".git", "__pycache__", ".pytest_cache"))
            target = work / rel
            text = target.read_text(encoding="utf-8").replace("\r\n", "\n")
            if text.count(old) != 1:
                print(f"[ERROR ] mutant {index}: pattern not found exactly once: {desc}")
                return 2
            target.write_text(text.replace(old, new), encoding="utf-8")

            build = work / "build"
            if run(["cmake", "-S", ".", "-B", "build", "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release"], work) != 0:
                print("[ERROR ] cmake configure failed")
                return 2
            if run(["cmake", "--build", "build"], work) != 0:
                print(f"[ERROR ] mutant {index} failed to compile: {desc}")
                return 2
            unit = run(["ctest", "--test-dir", "build"], work)
            system = run([sys.executable, "-m", "pytest", "-q", "-x"], work)
            killed = unit != 0 or system != 0
            by = " + ".join(n for n, rc in (("unit", unit), ("system", system)) if rc != 0) or "nothing"
            print(f"[{'KILLED' if killed else 'SURVIVED'}] {desc}  (caught by: {by})")
            if not killed:
                survivors.append(desc)
            shutil.rmtree(work, ignore_errors=True)

    print(f"\n{len(MUTANTS) - len(survivors)}/{len(MUTANTS)} mutants killed")
    return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
