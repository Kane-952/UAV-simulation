# Inspection system · Qualification update

**20 December 2026**　|　[11 of 16 criteria passed](../reports/qualification.csv)　|　[6 of 11 issues closed](../program/issues.csv)

**Decision requested.** Keep the detector at 0.25. Request comparable terms for a supported PX4 airframe and a standard camera mount. Keep the machined quick-release rail off the first build schedule.

### Evidence ready

- **Flight software.** Five PX4 SITL traces passed 128 checks. A separate implementation found all 11 waypoint holds, nine completed inspections and five landings followed by disarm. The longest final offset from Home was 1.368 m. [Evidence](../reports/crosscheck.csv)
- **Incident I03.** The first full inspection stopped at WP1 with 17/24 checks. Reading the nested result and validating its identity restored three successive 24/24 runs. Empty detections now have a regression case. [Incident review](incident.md)
- **Perception I11.** WP3 delivered an empty result on a labeled car image. At 0.20 it still misses the car. At 0.01 the pilot review queue grows from 19 to 91 candidates. Retain 0.25 and review empty results. [Diagnostics](change.md)
- **Hardware preparation.** The desktop carrier has a closed mesh and twelve verified hole locations. Local file replay reproduced the three archived image counts. [Bench instructions](hardware.md) · [Carrier files](../hardware/README.md)

### Decisions ahead

| Priority | Accountable function | Next check | Evidence needed to proceed |
|---|---|---|---|
| P0 · first aircraft order | Integration and Sourcing | Before G0 | Revision-specific mounting proof, activation and identification support, complete landed cost and delivery terms. [A15–A16](../program/actions.csv) |
| P1 · evidence review | QA | Before W05 | Dated independent verdict on one inspection and one fault. [Q10](review.md) |
| P1 · perception | Vision and Data | Before W07 | Resolve three disputed boxes and one pending candidate, then lock a separate evaluation set. [Q12](change.md) |
| P1 · design battery | Sourcing | Before substitution | Domestic quotation, connector revision and weighed installed configuration. [Q11](../sourcing/request.md) |
| Physical trial | Mechanical and Integration | At bench access, then approved build | Camera transfer witness for Q15 and measured mass and endurance for Q13. [Trial plan](../program/flight-plan.csv) · [Record checker](../qualification/trials.py) |

**Proposed planning checkpoint · 23 December 2026.** Compare available evidence with G0 and assign outstanding requests. The threshold review takes nine working days with one reviewer or eight with two, starting when scope is accepted. [Schedule and assumptions](program.md)

[First weekly brief](week-1.md) · [Second weekly brief](week-2.md) · [Risk register](../program/risks.csv) · [Review agenda](meetings.md)
