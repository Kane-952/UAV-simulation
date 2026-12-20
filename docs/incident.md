# I03 | A successful inference stopped the first inspection

**Disposition · Closed for the recorded software workflow.** The first run stopped at WP1 with 17 of 24 checks passing. Three repeat runs completed every waypoint and passed 24 of 24 checks each. The handoff between the vision process and the mission reader caused the interruption.

## Evidence and containment

| Elapsed time | Evidence in the failed run | Consequence |
|---:|---|---|
| 25.680 s | WP1 reached | Vehicle entered the inspection area |
| 30.316 s | Inspection triggered | The detector wrote a batch with one record |
| 32.695 s | `KeyError('sample_id')` | The mission missed WP2, WP3 and normal return |
| 45.611 s | Landing observed | Recovery event retained |
| 48.231 s | Disarm observed | The recorded run remains failed |

[Failure events](../evidence/failed_wp1.json) · [Original batch](../evidence/batches/run_20261005T153533Z_inspection/WP1.json) · [Attempt ledger](../evidence/attempts.json)

Landing and disarm during recovery do not meet the normal return-to-Home criteria. The seven failed checks remain in the ledger. Two earlier failed smoke tests and one successful smoke test are recorded separately from the five accepted missions.

## Root cause and correction

The integration reader treated the exported batch as one image record. This reduced example reproduces the failing lookup against the original file.

```python
batch["sample_id"]                     # raises KeyError
item = batch["results"][0]             # historical fix
item["sample_id"], item["run_id"]      # must match the requested sample and flight:waypoint
```

The historical patch checked both identifiers. The [offline contract](../qualification/inspection.py) additionally checks schema version, exactly one result, record count, source, workflow context, candidate count and the pending review state. A valid frame can contain zero detections. An empty batch is an error.

| Control | Expected behavior | Evidence |
|---|---|---|
| Original WP1 payload | Old lookup raises the logged exception. Fixed reader returns one candidate. | [Regression suite](../tests/test_inspection.py) |
| Wrong sample, run, waypoint or source | Reject the receipt | [Contract implementation](../qualification/inspection.py) |
| Valid WP3 receipts | Accept all three zero-detection results | [Cross-check](../reports/crosscheck.csv) |
| Return command acknowledged without airborne RTL | Reject the flight | [Negative controls](../tests/test_crosscheck.py) |

Run `python -m unittest tests.test_inspection tests.test_crosscheck -v`. The historical correction is visible in the repeated runs. The additional guards are offline regression controls added during packaging.

## Reopen criteria

Reopen I03 if a batch joins a different flight, a valid empty detection set blocks progression, or a failed receipt becomes a completion event. Assign the schema to Vision, the reader to Software and regression evidence to QA. Re-run the contract suite before integrating a revised export. The assigned functions describe the review workflow.
