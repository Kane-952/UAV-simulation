# Qualification review

**Local result · Accept the recorded software workflow for replay.** Qualification of a physical aircraft, supplier release and approval of CR-01 remain separate decisions.

[16 requirements with evidence](../reports/qualification.csv) · [128 named checks](../reports/checks.csv) · [Issue log](../program/issues.csv) · [Interface owners](../program/interfaces.csv)

## Two independent computations

1. The competition verifier reads each run's original telemetry, metadata, event and freshness records. It replays safety commands against the recorded policy fingerprints. Three inspection runs return 24/24 checks each and two fault runs return 28/28 each.
2. [The second reader](../qualification/crosscheck.py) reads CSV rows directly. It never imports the first verifier or reads its verdict. It reconstructs the milestone sequence, checks all position samples during each hold, joins the nine AI receipts to their batches, and searches telemetry for airborne return mode before landing. It uses the same recordings and acceptance configuration.

| Indicator | Cross-check |
|---|---|
| Recorded data | 2,354 telemetry samples and 3,553 events |
| Sampled hold spans | All 11 meet 4 s. The shortest is 4.440 s. |
| Inspection results | 9 receipts across 3 normal missions, including 3 valid zero-detection results |
| Return evidence | Both injected faults have a return request, a flight-mode sample and a return event |
| Final samples | 5 on the ground and disarmed. Horizontal distance from Home ranges from 1.182 to 1.368 m. |

[Independent results](../reports/crosscheck.csv) · [Original verdicts](../reports/missions.csv) · [Attempt history](../evidence/attempts.json)

The return event and first recorded telemetry sample have different timestamps because they come from distinct observation streams. For AI failure, the return event was logged at 33.146 s and the first return sample at 33.221 s. Compare each with the earlier 32.536 s command request. All elapsed times use the start of the individual run.

## Release checks and negative controls

```bash
python -I -S -B verify.py --verbose
python -m qualification.crosscheck
python -m unittest tests.test_crosscheck tests.test_bench -v
```

The negative controls alter copied data in memory or use temporary files. Examples include a return acknowledgment with no airborne return, a final sample outside Home tolerance, a swapped mission ID, a read timeout and a partial transfer. Each has to fail its check. Input fingerprints are separate from semantic checks.

## Independent human review request

**Status · Pending.** Use an unmodified export on another computer. Record the archive revision, interpreter and date. Run the commands above. Select one complete inspection and one fault mission. Check raw rows against the computed trace and note any mismatch. Inspect the three disputed candidates [in CR-01](change.md) using the original images if available. A human verdict is separate from the two executable computations.

Use [the review form](../program/review-form.csv) in a private copy. Record a reviewer alias, scope, evidence, exceptions and disposition. Link unresolved exceptions to an issue with an owner and next check. Close A01 after an independent verdict is recorded. No external review or sign-off is recorded in this export.
