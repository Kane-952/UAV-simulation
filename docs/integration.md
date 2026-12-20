# From a waypoint to a verified return

[Replay the five missions](https://kane-952.github.io/uav-engineering-qualification/#flight) · [Run ledger](../evidence/attempts.json) · [Mission criteria](../reports/checks.csv) · [Handoff incident](incident.md)

## How the simulation worked

The competition setup used PX4 v1.17.0 with the Gazebo Sim 8.15.0 `gz_x500` model in the `default` world. MAVSDK 4.0.3 ran under Ubuntu 22.04. Each inspection waypoint triggered an offline detector on a designated image. The simulator supplied flight state. Open Images supplied the perception inputs.

```mermaid
flowchart LR
  G[Gazebo x500] <--> P[PX4 SITL]
  P <--> M[MAVSDK mission]
  M -->|Waypoint reached| D[Image inspection]
  D -->|Batch| R[Check run and sample IDs]
  R -->|Valid receipt| M
  M -->|Fault| S[Safety policy]
  S -->|Return request| P
  P --> T[Telemetry]
  M --> E[Events]
  E --> V[Offline verification]
  T --> V
```

The [mission configuration](../simulation/px4_sitl/mission_config.yaml) defines the route. The [receipt reader](../qualification/inspection.py) checks the association between an image and its waypoint. The [safety policy](../safety/state_machine.py) and [command adapter](../simulation/mission_command_adapter.py) retain the versions used during acceptance.

## Trace a change from failure to regression

At WP1 the first mission read `sample_id` from the batch envelope. The detector had already written it inside `results[0]`. The [failed payload](../evidence/batches/run_20261005T153533Z_inspection/WP1.json) reproduces the exception. The revised reader checked for exactly one result and matched the run and sample identifiers. The revised mission also set Home to the current takeoff site before departure.

| Archived mission source | SHA-256 of `run_inspection_mission.py` | Checks |
|---|---|---|
| 15:35:33 UTC | `4469481e8a9f3b5b3d2233fa76bb28b06ec375500ed60f92a72a93cc1a31ec81` | 17/24 |
| 15:37:52 UTC | `a12c181567714cb8f010fcc74eadb22601d08132e9e6b7782f5554cf1a33d377` | 24/24 |

Two more [regular inspections](../reports/missions.csv) passed 24/24 each. An empty detection list at WP3 was a valid software response. The [perception review](change.md) separately tracks the missed car.

## Inspect a return

Select the AI failure or low energy trace. Follow the fault marker to the request, the first sampled return-to-launch (RTL) state, landing and disarm. Times are seconds since the start of each run.

| Trigger | Fault | Request | First RTL sample | Landed | Disarmed | Checks |
|---|---:|---:|---:|---:|---:|---:|
| AI failure | 32.499 | 32.536 | 33.221 | 75.148 | 77.372 | 28/28 |
| Low energy | 31.586 | 31.631 | 32.230 | 74.269 | 76.301 | 28/28 |

The [cross-check](../qualification/crosscheck.py) matches events against telemetry. The [result table](../reports/crosscheck.csv) preserves both the asynchronous RTL event and the first telemetry sample in that mode. The [negative tests](../tests/test_crosscheck.py) reject a return that has a command acknowledgement but no airborne RTL state.

## Reproduce the review

Run from the repository root with Python 3.11 or 3.12. These commands read exported evidence offline.

```bash
python -m unittest tests.test_inspection tests.test_crosscheck -v
python -m qualification.crosscheck
python -I -S -B verify.py
```

The [campus video excerpt](assets/inspection.gif) illustrates the flight sequence. The [trace plot](assets/flight.svg) uses the accepted default-world runs. The [460 mm design](design.md) is a separate engineering study.
