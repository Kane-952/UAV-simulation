# CR-01 | Should the confidence threshold move from 0.25 to 0.35?

**Decision · Retain 0.25.** The higher threshold removes three unmatched detections. Reviewers had marked all three as vehicles. Both rejected candidates remain above the proposed threshold. Raising the threshold would therefore leave the two known review mistakes in the queue and remove three potentially useful observations.

| Pilot subset | 0.25 baseline | 0.35 candidate |
|---|---:|---:|
| Detections to review | 19 | 16 |
| Matches / unmatched detections / missed boxes | 12 / 7 / 6 | 12 / 4 / 6 |
| Precision / recall | 63.16% / 66.67% | 75.00% / 66.67% |
| Historic decisions retained, confirmed / rejected / pending | 16 / 2 / 1 | 13 / 2 / 1 |

The comparison uses identical predictions on 20 Open Images validation images with 18 car boxes. A detection is a match if its IoU with an unmatched label is at least 0.50. Human review records whether a person accepted the visible candidate. [All 19 decisions](../reports/change_impact.csv) · [Five thresholds](../reports/thresholds.csv)

### I11 · What if an accepted result contains no detections?

Each normal flight used the same three test images. All nine outputs agree with the original image hashes, candidate IDs, coordinates and scores. Counting each image once, WP1 has one correct match. WP2 has one match and one unmatched candidate. WP3 has a valid empty batch and one missed annotated car. The software acceptance checks its handoff. Perception checks the labeled object.

| Diagnostic cutoff | WP3 matches | WP3 unmatched | WP3 missed | Unmatched across 20 images | Missed across 20 images |
|---|---:|---:|---:|---:|---:|
| 0.25 | 0 | 0 | 1 | 7 | 6 |
| 0.20 | 0 | 1 | 1 | 8 | 6 |
| 0.01 | 1 | 2 | 0 | 76 | 3 |

The highest-scoring WP3 candidate scores 0.205266 and overlaps the label at IoU 0.094049. The best-scoring candidate that actually matches scores 0.011646. At the diagnostic cutoff of 0.01, the 20-image review queue grows from 19 to 91 boxes. Keep zero-detection images in the manual review queue. Evaluate future changes against held-out labels before changing the flight workflow.

[Predictions by waypoint](../reports/waypoints.csv) · [Regression tests](../tests/test_stations.py) · [Action A18](../program/actions.csv)

### Disagreement review

| Detection | Score | Historical review rationale | Required decision |
|---|---:|---|---|
| `003a5aaf6d17c917:d005` | 0.260277 | Separate roof and windshield in the background | Verify separation from the foreground vehicle |
| `008637722500f239:d003` | 0.266508 | Small distant rooftop and windows | Check visibility against labeling rules |
| `008637722500f239:d004` | 0.265376 | Vehicle body cut by the image edge | Decide whether the visible fraction qualifies |

Re-examine these crops independently alongside the still-pending `003a5aaf6d17c917:d004`. Keep original labels, reviewer judgments and any adjudication in separate fields. Preserve the register even when a decision changes.

### Proposed review conditions

1. Lock the image set, check usage permissions and review content duplicates before comparing thresholds. [The 100 proposed IDs](../evidence/vision/holdout.json) comprise 60 positive and 40 verified-negative entries with 119 reference boxes. They share no ID with the pilot. The local selection excludes duplicate original checksums, landing URLs and author-profile URLs. Actual image content and independent labels still need review.
2. Score both settings with the same image bytes, model hash, preprocessing and IoU policy. Retain a paired table by detection ID. Check dropped vehicles, small objects and image-edge cases separately.
3. Require fewer adjudicated false alerts with no additional missed confirmed vehicles on the locked set. Require the batch contract and both fault traces to pass again. The review owner records any exception before a change can proceed.
4. If evidence is incomplete or acceptance fails, retain 0.25 in [the detector configuration](../configs/vision.json). Keep the five archived missions immutable. A candidate configuration belongs to a separate revision.

### Reproduction

```bash
python -m qualification.vision
python -m qualification.stations
python -m qualification.holdout
python -m unittest tests.test_change tests.test_vision -v
```

To reproduce the ID selection offline, place the three CSVs listed in [the source notes](../SOURCES.md) in a separate folder and pass `--raw local/metadata` to the holdout command. It compares the reconstructed list and source fingerprints. No images are downloaded. [Proposed work and dependencies](../program/work.csv)
