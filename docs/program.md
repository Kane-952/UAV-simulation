# Program review

[Current decision brief](status.md) · [Aircraft options](aircraft.zh-CN.md) · [Physical acceptance plan](../program/flight-plan.csv)

The project combines a removable camera payload, an offline detector and flight-software verification. The system review asks three questions. Did the mission meet the agreed criteria? Does the evidence survive a clean export? Which choices still need people or hardware?

| Decision | Status | Next evidence |
|---|---|---|
| Recorded software acceptance | Verified locally | [Trace matrix](../reports/qualification.csv) and [second computation](review.md) |
| Threshold change | Retain 0.25 | [CR-01](change.md) and independent review of affected boxes |
| Battery supply | Hold | [Written domestic terms](../sourcing/request.md) and connector revision |
| Physical integration | Deferred | [Camera trial](hardware.md) before any new hardware claims |

### Work completed

| Date | Deliverable | Evidence |
|---|---|---|
| 3–4 Oct 2026 | Mass baseline, propulsion and perception review | [Milestone extracts](../evidence/milestones.json) |
| 5 Oct UTC | Smoke tests, WP1 correction and five accepted PX4 missions | [Attempt history](../evidence/attempts.json) |
| 8–9 Oct | Candidate review and presentation revision | [Review counts](../evidence/vision/review.json) |
| 13 Oct | Corrected world and safety evidence in the competition package | [Issue I04](../program/issues.csv) |
| 19 Dec | Independent replay, regression tests, supply screen and desktop camera software | [Local review](review.md) and [bench receipt](../evidence/bench_smoke.json) |
| 20 Dec | Verified all nine waypoint outputs and isolated one missed vehicle in a valid empty batch | [I11 diagnostics](change.md) |

Dates label recorded milestones. The early planning draft included multimodal target detection. The delivered scope was RGB vehicle inspection and task safety. This timeline tracks that delivered scope. The October weekly briefs reconstruct the record and do not claim a meeting took place.

[Week ending 6 Oct](week-1.md) · [Week ending 13 Oct](week-2.md) · [Open actions](../program/actions.csv) · [Decisions](../program/decisions.csv) · [Risks](../program/risks.csv)

## Proposed work for CR-01

![Dependency and resource plan for the threshold review](assets/schedule.svg)

The [work breakdown](../program/work.csv) uses relative working days. D1 begins after a review owner accepts scope. These duration estimates describe a planning exercise. The roles indicate who owns each handoff. The scheduler assumes one available person per function unless the QA capacity is changed. Tasks run without interruption. The first available task in file order takes any shared slot.

| Capacity or change | Review day | Management decision |
|---|---:|---|
| One QA reviewer | D9 | Label review W05 and contract check W06 both become ready on D4. Run W05 first. |
| Two QA reviewers | D8 | Run both checks on D4 if the second reviewer is confirmed. |
| W02 needs two more days | D10 | Start W06 on D4 while the samples are pending. Recover one day of the two-day slip. |

```bash
python -m qualification.planning
python -m qualification.planning --qa 2
python -m qualification.planning --delay W02 2
```

[Computed schedules](../reports/schedule.csv) · [Ten handoffs](../program/interfaces.csv) · [Meeting and escalation workflow](meetings.md)

## How to use the registers

Start with [actions](../program/actions.csv) and filter for Waiting. Check the predecessor and receiving role before assigning a review date. Record observed problems in [issues](../program/issues.csv) and potential future failures in [risks](../program/risks.csv). Keep a separate [decision log](../program/decisions.csv) with reconsideration triggers. A P0 blocks the affected acceptance decision, P1 needs an owner before the next relevant gate, and P2 tracks remaining follow-up. These are project triage conventions.

If a work item changes, update the source CSV, run `python verify.py --refresh`, review the report diff and rerun `python verify.py`. Use a private copy for real names, vendor replies and camera captures. The frozen inputs are historical evidence.
