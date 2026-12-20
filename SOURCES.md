# Sources and reuse

## Project records

The original competition team contributed the airframe study, inspection experiments, test analysis and presentation. The public edition adds offline regression checks, interactive trace review, a qualification register and procurement comparisons.

The [campus demonstration](docs/assets/inspection.gif) uses six time-compressed excerpts from the team’s Gazebo recording. The scorecard alongside it summarizes the separate [five default-world missions](reports/missions.csv). The layout and plate drawings come from the engineering design study.

- [Milestone extracts](evidence/milestones.json) preserve dates, source filenames and archive fingerprints from the 2026 competition project. Large submission documents and personal registration material stay outside this repository.
- [Nine original attempts](evidence/attempts.json) include two failed smoke tests, one passed smoke test, one failed inspection, three passed inspections and two passed fault cases. Five accepted mission folders contain the telemetry and events used for software verification.
- The telemetry retains the original SITL sample values. The export removes machine and connection details from connection events and output paths from AI completion events. The two safety-adapter events retain the source fingerprints needed for replay. Each run includes a reduced metadata record and the freshness description. The [manifest](evidence/manifest.json) covers these exported bytes, the policy source, test expectations, detector configuration and frozen inputs.
- A single PX4 simulation session produced the five accepted runs. Their coordinates are simulated. The separate camera programs never connect to PX4. Project diagrams show the 460 mm design, while flight logs use the reference x500.
- The software tests use hand-specified synthetic observations. The policy and adapter are byte-matched to the original accepted run snapshots. The original PX4 verifier is retained from the portable submission. Test definitions were separated from a historical archive-preservation check. New Python code evaluates the handoff, cross-checks traces, screens components and schedules the review.

## Perception

[YOLOv5 v7.0](https://github.com/ultralytics/yolov5/tree/v7.0) and the [version-specific GPL-3.0 text](https://github.com/ultralytics/yolov5/blob/v7.0/LICENSE) identify the upstream release. The [configuration](configs/vision.json) gives the model URL and fingerprint. The ONNX weights, runtime packages and photographs are obtained separately. The ground application uses ONNX Runtime CPU inference and independent image preprocessing and postprocessing.

[Open Images](https://storage.googleapis.com/openimages/web/factsfigures_v7.html) annotations by Google LLC are distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The pilot and proposed metadata use validation labels. Changes include selecting samples, mapping car descendants to car, excluding group, depiction and inside cases, merging near-duplicate boxes at IoU ≥ 0.98 and converting pilot boxes to pixel coordinates. The [sample index](evidence/vision/samples.json) lists the dataset source URLs, image IDs and original image fingerprints. Images have individual source rights. Check those terms before obtaining or redistributing a photograph.

To reconstruct the CR-01 candidate metadata, use the following names in a private folder. The hashes are recorded in [holdout.json](evidence/vision/holdout.json).

| Name | Source |
|---|---|
| metadata.csv | [Validation image metadata](https://storage.googleapis.com/openimages/2018_04/validation/validation-images-with-rotation.csv) |
| boxes.csv | [Validation bounding boxes](https://storage.googleapis.com/openimages/v5/validation-annotations-bbox.csv) |
| human_labels.csv | [Verified validation labels](https://storage.googleapis.com/openimages/v5/validation-annotations-human-imagelabels-boxable.csv) |

## Components and software

The [design configuration](configs/design_config.yaml) records component URLs and calculation assumptions. [Supplier references](evidence/catalog.json) are dated 2026-10-04. The [battery comparison](evidence/battery_tradeoff.csv) retains the manufacturer's nameplate values used in the original study. Hardware documentation links appear with the [bench instructions](docs/hardware.md).

Aircraft options were checked on 19 December 2026. The [line-item register](sourcing/aircraft.csv) gives manufacturer or retailer URLs for listed items and flags entries that need a quotation. The [procurement guide](docs/aircraft.zh-CN.md) cites the control, mounting, radio and registration sources used in the comparison.

The historical simulation used Ubuntu 22.04, PX4 v1.17.0, Gazebo 8.15.0 and MAVSDK 4.0.3. Their binaries and SDKs are not distributed here. Third-party terms apply to their respective materials.
