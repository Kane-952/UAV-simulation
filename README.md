# UAV Inspection | Engineering Qualification

**[Open interactive replay](https://kane-952.github.io/uav-engineering-qualification/#flight)** · [中文说明](README.zh-CN.md) · [Qualification update](docs/status.md) · [Program plan](docs/program.md) · [Physical build options](docs/aircraft.zh-CN.md)

A modular quadrotor inspection project links PX4 mission logs, vehicle detection, hardware sizing and build decisions. **Five accepted software-in-the-loop missions passed 128 checks.** The recorded runs include three inspections and two early returns triggered by AI failure and low energy.

![PX4 x500 taking off, inspecting the campus and returning in Gazebo](docs/assets/inspection.gif)

*Left · Gazebo campus demonstration, edited for time. Right · Acceptance results from five separate runs in the default world.*

## Follow one issue from failure to acceptance

The first inspection stopped at WP1 even though the detector had written a result. The reader expected an image ID on the batch itself. Reading the single result and checking both sample and mission IDs brought the inspection from **17/24 to 24/24 checks in three consecutive repeats**. [See the original payload and fix](docs/incident.md) · [Trace the integration](docs/integration.md)

![Ground tracks and altitude traces from the original PX4 missions](docs/assets/flight.svg)

[Compare return times](https://kane-952.github.io/uav-engineering-qualification/#flight) · [Inspect 128 checks](reports/checks.csv) · [Review the 16 acceptance criteria](https://kane-952.github.io/uav-engineering-qualification/#quality)

## From simulation to build planning

| 460 mm aircraft concept | Removable camera pod plate |
|:---:|:---:|
| ![Airframe layout](docs/assets/airframe.png) | ![Plate geometry](docs/assets/plate.png) |

Two cutouts reduce calculated plate mass by **17.84 g (46.20%)**. The [24-line BOM](reports/bom.csv) accounts for the payload separately. Explore the [mounting interface](docs/assets/interface.png), [3D bench carrier](hardware/B01-R1.stl) and [five aircraft options](https://kane-952.github.io/uav-engineering-qualification/#supply).

<details>
<summary>Program review · 9 work packages, 10 handoffs and 3 staffing or delay scenarios</summary>

![Review schedule with dependencies](docs/assets/schedule.svg)

[Compare schedules](https://kane-952.github.io/uav-engineering-qualification/#plan) · [Check interfaces](program/interfaces.csv) · [Review risks](program/risks.csv) · [Week 1](docs/week-1.md) · [Week 2](docs/week-2.md)

</details>

## Replay the evidence

For offline review, download or clone the repository. Open [docs/index.html](docs/index.html) locally in a modern browser. Select a run, jump to a waypoint event or compare the fault and return times. The six views also cover review staffing, open risks, model changes, mechanical design and procurement. The interface is in Chinese.

Run the verifier from the repository root with Python 3.11 or 3.12. It uses the standard library and the packaged records.

```bash
python -I -S -B verify.py
```

The verifier runs 110 automated tests, checks 49 frozen files, replays the recorded decisions and compares regenerated reports and CAD geometry with the checked-in copies. A mismatch exits with a nonzero status. The historical simulations used PX4 v1.17.0, Gazebo `gz_x500` and the `default` world. At each inspection point the vision step ran on a designated test photograph.

| Question | Finding | Inspect |
|---|---|---|
| How did a failed mission recover? | The WP1 result reader was fixed after 17/24 checks. Three repeats passed 24/24 each. | [Root cause and regression](docs/incident.md) |
| Did each return finish? | The two fault runs passed 28/28 each. A second implementation checked telemetry, return mode and final disarm. | [Five traces](reports/crosscheck.csv) · [All checks](reports/checks.csv) |
| Would a higher threshold reduce review work? | Raising 0.25 to 0.35 removes three candidates previously confirmed by a reviewer and keeps both rejected ones. Retain 0.25. | [CR-01](docs/change.md) · [Affected detections](reports/change_impact.csv) |
| What changes the delivery date? | Adding one QA reviewer moves the proposed decision from day 9 to day 8. A two-day sample delay moves it to day 10. | [Work plan and assumptions](docs/program.md) |
| What could be assembled first? | A USB camera or a Pi camera can feed the ground pipeline. Five aircraft configurations have separate shopping lists and a staged trial plan. | [Bench](docs/hardware.md) · [Procurement](sourcing/aircraft.csv) · [Trial gates](program/flight-plan.csv) |

## Review one subsystem

```bash
python -m qualification.crosscheck
python -m qualification.vision
python -m qualification.stations
python -m qualification.planning --qa 2
python -m qualification.platforms
python -m unittest tests.test_inspection tests.test_crosscheck -v
```

- [Mission evidence](evidence/attempts.json) preserves all nine attempts. The five accepted missions contain 2,354 telemetry samples and 3,553 events. [Safety cases](reports/scenarios.csv) cover 30 policy and 12 adapter scenarios.
- [Perception](reports/thresholds.csv) re-scores 411 predictions against 18 car boxes on 20 Open Images samples. AP50 is 71.40%. The optional [camera workflow](docs/hardware.md) accepts JPEGs, local video, USB cameras and Raspberry Pi capture. It creates a session manifest, an annotated HTML report and a handoff record.
- [Waypoint diagnostics](reports/waypoints.csv) distinguish a correctly delivered empty result from a missed car. At 0.20 the highest-scoring WP3 box still misses. At 0.01 the car is found but the pilot review queue grows from 19 to 91 boxes.
- [Mechanical design](docs/design.md) budgets 1,428.16 g for the 460 mm concept, including a 162.16 g camera pod. The [desktop carrier](hardware/README.md) includes a paper gauge, STL and DXF. Each commercial airframe gets a separate weighed baseline.
- [Qualification matrix](reports/qualification.csv) maps each criterion to its revision, function, result and evidence. [Handoffs](program/interfaces.csv), [actions](program/actions.csv), [issues](program/issues.csv) and [risks](program/risks.csv) identify the remaining decisions.

The local verification covers recorded missions, software and calculated design evidence. Independent review, domestic supplier terms, physical camera acquisition and flight trials remain open. See [sources and reuse](SOURCES.md) for attribution and optional inputs.

For a completed field trial, the [sortie checker](qualification/trials.py) ties a private flight log to three images, their detector output and the operator's record. It checks repeated evidence and entered limits across at least three reviewed sorties. See the [file layout](docs/aircraft.zh-CN.md).

## Maintain the project

Keep new captures, model weights and responses under `local/`. Update the source registers before rebuilding derived outputs. Review the changes, then run the read-only check again.

```bash
python verify.py --refresh
python verify.py
```

The [workflow](.github/workflows/verify.yml) defines the same check on Windows and Linux. The evidence manifest preserves the competition baseline.
