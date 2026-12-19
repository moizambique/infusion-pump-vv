# Risk analysis (ISO 14971-style, simplified)

> Educational exercise. This is a simulation, not a real medical device, and it
> makes no claim of regulatory compliance. It shows how hazards flow into
> requirements and tests.

**Scales.** Severity: 1 Negligible, 2 Minor, 3 Serious, 4 Critical, 5 Catastrophic.
Probability before controls: 1 Improbable ... 5 Frequent. Risk = severity x probability
(1-5 acceptable, 6-12 reduce where practical, 15+ unacceptable).

| ID | Hazard | Hazardous situation | Sev | Prob (pre) | Risk (pre) | Risk controls (requirements) | Prob (post) | Risk (post) |
| --- | --- | --- | :-: | :-: | :-: | --- | :-: | :-: |
| H-01 | Over-infusion | Patient receives more drug than prescribed (no stop at VTBI, unintended restart, motor stuck on) | 5 | 3 | 15 | REQ-002, REQ-004, REQ-008, REQ-009, REQ-012, REQ-013 | 1 | 5 |
| H-02 | Under-infusion | Patient receives less drug than prescribed (wrong rate, inaccurate delivery, lost volume on pause) | 4 | 3 | 12 | REQ-001, REQ-009, REQ-012 | 1 | 4 |
| H-03 | Undetected occlusion | Blocked line delivers nothing or builds dangerous pressure | 4 | 3 | 12 | REQ-005 | 1 | 4 |
| H-04 | Air embolism | Air in the line reaches the patient | 5 | 2 | 10 | REQ-006, REQ-014 | 1 | 5 |
| H-05 | Power loss mid-therapy | Battery runs flat with no warning | 3 | 3 | 9 | REQ-007 | 1 | 3 |
| H-06 | Alarm dismissed without fixing the cause | Delivery restarts while the fault persists | 5 | 3 | 15 | REQ-008, REQ-014 | 1 | 5 |
| H-07 | Wrong or accidental settings | Mistyped values, changes during infusion, corrupted command accepted | 4 | 4 | 16 | REQ-001, REQ-003, REQ-010, REQ-011, REQ-015 | 2 | 8 |

## Residual risk notes

- H-07 keeps the highest residual risk (8). A real device would add a confirmation step and
  a drug library with hard and soft dose limits. Both are out of scope here and listed on the roadmap.
- Sensor failure (a stuck pressure or air sensor) is not modelled. A real design needs
  redundant sensing and self-test. That is the next hazard to analyse.
- Every control above maps to at least one automated test; see the generated
  traceability matrix (`python tools/traceability.py`).
