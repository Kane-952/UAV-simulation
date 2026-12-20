"""Independent, standard-library evaluation of the phase-3 car demonstration.

This evaluates supplied predictions; it never creates ground truth from a model
prediction. It is a small-subset, project-defined IoU=0.5 evaluation, not the
official Open Images benchmark protocol or a campus/aerial accuracy claim.
"""

from __future__ import annotations

import argparse
import json
import math
from numbers import Real
from pathlib import Path
from typing import Any


TARGET_CLASS = "car"
ANNOTATION_STATUSES = {"POSITIVE_BOXES", "VERIFIED_NEGATIVE"}


def _finite_number(value: Any, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _identifier(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value


def _box(value: Any, width: int, height: int, name: str) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError(f"{name} must contain four xyxy coordinates")
    x1, y1, x2, y2 = [_finite_number(x, name) for x in value]
    if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
        raise ValueError(f"{name} must have positive area inside the image")
    return [x1, y1, x2, y2]


def box_iou(first: list[float], second: list[float]) -> float:
    """Continuous-coordinate intersection over union; no '+1 pixel' offset."""
    overlap_width = max(0.0, min(first[2], second[2]) - max(first[0], second[0]))
    overlap_height = max(0.0, min(first[3], second[3]) - max(first[1], second[1]))
    intersection = overlap_width * overlap_height
    first_area = (first[2] - first[0]) * (first[3] - first[1])
    second_area = (second[2] - second[0]) * (second[3] - second[1])
    return intersection / (first_area + second_area - intersection)


def _validate_samples(samples: Any) -> list[dict[str, Any]]:
    if isinstance(samples, dict):
        samples = samples.get("samples")
    if not isinstance(samples, list) or not samples:
        raise ValueError("samples must be a non-empty list or a manifest with samples")
    validated = []
    identifiers = set()
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise ValueError(f"sample {index} must be an object")
        sample_id = _identifier(sample.get("sample_id"), "sample_id")
        if sample_id in identifiers:
            raise ValueError(f"duplicate sample_id: {sample_id}")
        identifiers.add(sample_id)
        image_path = _identifier(sample.get("image_path"), f"{sample_id}.image_path")
        width, height = sample.get("width"), sample.get("height")
        for dimension, name in ((width, "width"), (height, "height")):
            if isinstance(dimension, bool) or not isinstance(dimension, int) or dimension <= 0:
                raise ValueError(f"{sample_id}.{name} must be a positive integer")
        status = sample.get("annotation_status")
        if status not in ANNOTATION_STATUSES:
            raise ValueError(f"{sample_id} lacks a supported verified annotation status")
        raw_ground_truth = sample.get("ground_truth")
        if not isinstance(raw_ground_truth, list):
            raise ValueError(f"{sample_id}.ground_truth must be a list")
        if status == "VERIFIED_NEGATIVE" and raw_ground_truth:
            raise ValueError(f"{sample_id}: VERIFIED_NEGATIVE cannot contain car boxes")
        if status == "POSITIVE_BOXES" and not raw_ground_truth:
            raise ValueError(f"{sample_id}: POSITIVE_BOXES must contain car boxes")
        ground_truth = []
        for gt_index, annotation in enumerate(raw_ground_truth):
            if not isinstance(annotation, dict) or annotation.get("class_name") != TARGET_CLASS:
                raise ValueError(f"{sample_id}: this evaluation accepts only car ground truth")
            ground_truth.append({
                "gt_index": gt_index,
                "class_name": TARGET_CLASS,
                "bbox": _box(annotation.get("bbox"), width, height,
                             f"{sample_id}.ground_truth[{gt_index}].bbox"),
            })
        validated.append({
            "sample_id": sample_id,
            "image_path": image_path,
            "width": width,
            "height": height,
            "annotation_status": status,
            "ground_truth": ground_truth,
        })
    return validated


def _validate_predictions(predictions: Any, samples: list[dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]], int]:
    if not isinstance(predictions, list):
        raise ValueError("predictions must be a list of InspectionResult objects")
    sample_by_id = {sample["sample_id"]: sample for sample in samples}
    by_sample = {}
    ignored_non_target = 0
    for result in predictions:
        if not isinstance(result, dict):
            raise ValueError("each prediction result must be an object")
        sample_id = _identifier(result.get("sample_id"), "prediction.sample_id")
        if sample_id not in sample_by_id:
            raise ValueError(f"prediction has an unknown sample_id: {sample_id}")
        if sample_id in by_sample:
            raise ValueError(f"duplicate prediction sample_id: {sample_id}")
        detections = result.get("detections")
        if not isinstance(detections, list):
            raise ValueError(f"{sample_id}.detections must be a list, including for zero detections")
        sample = sample_by_id[sample_id]
        normalized = []
        detection_ids = set()
        for detection_index, detection in enumerate(detections):
            if not isinstance(detection, dict):
                raise ValueError(f"{sample_id}: each detection must be an object")
            class_name = _identifier(detection.get("class_name"), "detection.class_name")
            confidence = _finite_number(detection.get("confidence"), "detection.confidence")
            if not 0 <= confidence <= 1:
                raise ValueError(f"{sample_id}: confidence must be between 0 and 1")
            bbox = _box(detection.get("bbox"), sample["width"], sample["height"],
                        f"{sample_id}.detections[{detection_index}].bbox")
            detection_id = _identifier(
                detection.get("detection_id", f"{sample_id}:prediction:{detection_index}"),
                "detection_id",
            )
            if detection_id in detection_ids:
                raise ValueError(f"{sample_id}: duplicate detection_id {detection_id}")
            detection_ids.add(detection_id)
            if class_name != TARGET_CLASS:
                ignored_non_target += 1
                continue
            normalized.append({
                "sample_id": sample_id,
                "detection_id": detection_id,
                "detection_index": detection_index,
                "class_name": class_name,
                "confidence": confidence,
                "bbox": bbox,
            })
        by_sample[sample_id] = normalized
    missing = set(sample_by_id) - set(by_sample)
    if missing:
        raise ValueError(f"missing InspectionResult for samples: {', '.join(sorted(missing))}")
    return by_sample, ignored_non_target


def _match(predictions: list[dict[str, Any]], ground_truth: list[dict[str, Any]],
           iou_threshold: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Greedy score order, highest IoU among unmatched boxes, one match per GT."""
    matches = []
    unmatched = set(range(len(ground_truth)))
    gt_to_detection = {}
    ranked = sorted(predictions, key=lambda item: (-item["confidence"], item["detection_index"]))
    for prediction in ranked:
        best_gt = None
        best_iou = 0.0
        for gt_index in sorted(unmatched):
            overlap = box_iou(prediction["bbox"], ground_truth[gt_index]["bbox"])
            if best_gt is None or overlap > best_iou:
                best_gt, best_iou = gt_index, overlap
        matched = best_gt is not None and best_iou >= iou_threshold
        match = dict(prediction)
        match.update({
            "status": "TP" if matched else "FP",
            "matched_gt_index": best_gt if matched else None,
            "match_iou": best_iou if matched else None,
            "best_unmatched_gt_iou": best_iou if best_gt is not None else None,
        })
        if matched:
            unmatched.remove(best_gt)
            gt_to_detection[best_gt] = match
        matches.append(match)
    gt_matches = []
    for gt_index, annotation in enumerate(ground_truth):
        detection = gt_to_detection.get(gt_index)
        gt_matches.append({
            **annotation,
            "status": "MATCHED" if detection else "FN",
            "matched_detection_id": detection["detection_id"] if detection else None,
            "match_iou": detection["match_iou"] if detection else None,
        })
    return matches, gt_matches


def _precision_recall(tp: int, fp: int, gt_count: int) -> tuple[float | None, float | None]:
    # A verified-negative-only image/set does not support positive-class P/R.
    if gt_count == 0:
        return None, None
    return (tp / (tp + fp) if tp + fp else None), tp / gt_count


def _average_precision(matches: list[dict[str, Any]], gt_count: int) -> tuple[float | None, list[dict[str, float]]]:
    if gt_count == 0:
        return None, []
    ranked = sorted(matches, key=lambda item: (
        -item["confidence"], item["sample_id"], item["detection_index"],
    ))
    cumulative_tp = 0
    points = []
    for rank, match in enumerate(ranked, start=1):
        cumulative_tp += int(match["status"] == "TP")
        points.append({
            "confidence": match["confidence"],
            "precision": cumulative_tp / rank,
            "recall": cumulative_tp / gt_count,
        })
    interpolation = []
    for index in range(101):
        recall_target = index / 100
        precision = max((point["precision"] for point in points
                         if point["recall"] >= recall_target), default=0.0)
        interpolation.append(precision)
    return sum(interpolation) / 101, points


def evaluate(predictions: list[dict[str, Any]], samples: list[dict[str, Any]] | dict[str, Any],
             confidence_threshold: float = 0.25, iou_threshold: float = 0.5) -> dict[str, Any]:
    """Evaluate car predictions against verified, caller-provided xyxy GT.

    Pass the complete low-threshold prediction list (project candidate floor
    0.001). Precision/recall use the operating threshold separately; AP uses all
    supplied target-class predictions. Missing outputs are rejected instead of
    silently being interpreted as zero detections.
    """
    confidence_threshold = _finite_number(confidence_threshold, "confidence_threshold")
    iou_threshold = _finite_number(iou_threshold, "iou_threshold")
    if not 0 <= confidence_threshold <= 1 or not 0 < iou_threshold <= 1:
        raise ValueError("confidence threshold must be in [0,1] and IoU threshold in (0,1]")
    validated_samples = _validate_samples(samples)
    by_sample, ignored_non_target = _validate_predictions(predictions, validated_samples)
    per_image = []
    ap_matches = []
    tp = fp = fn = gt_count = 0
    prediction_count = 0
    for sample in validated_samples:
        sample_id = sample["sample_id"]
        all_predictions = by_sample[sample_id]
        operating_predictions = [prediction for prediction in all_predictions
                                 if prediction["confidence"] >= confidence_threshold]
        prediction_matches, gt_matches = _match(operating_predictions, sample["ground_truth"], iou_threshold)
        ap_prediction_matches, _ = _match(all_predictions, sample["ground_truth"], iou_threshold)
        ap_matches.extend(ap_prediction_matches)
        image_tp = sum(match["status"] == "TP" for match in prediction_matches)
        image_fp = sum(match["status"] == "FP" for match in prediction_matches)
        image_gt_count = len(sample["ground_truth"])
        image_fn = image_gt_count - image_tp
        precision, recall = _precision_recall(image_tp, image_fp, image_gt_count)
        per_image.append({
            "sample_id": sample_id,
            "image_path": sample["image_path"],
            "annotation_status": sample["annotation_status"],
            "ground_truth_count": image_gt_count,
            "candidate_prediction_count": len(all_predictions),
            "operating_prediction_count": len(operating_predictions),
            "tp": image_tp, "fp": image_fp, "fn": image_fn,
            "precision": precision, "recall": recall,
            "prediction_matches": prediction_matches,
            "ground_truth_matches": gt_matches,
            "false_negatives": [annotation for annotation in gt_matches if annotation["status"] == "FN"],
            "ap_prediction_matches": ap_prediction_matches,
        })
        tp += image_tp
        fp += image_fp
        fn += image_fn
        gt_count += image_gt_count
        prediction_count += len(operating_predictions)
    precision, recall = _precision_recall(tp, fp, gt_count)
    ap, pr_points = _average_precision(ap_matches, gt_count)
    return {
        "evidence_status": "REAL SOFTWARE RESULT",
        "sample_count": len(validated_samples),
        "ground_truth_count": gt_count,
        "prediction_count_at_threshold": prediction_count,
        "candidate_prediction_count": len(ap_matches),
        "tp": tp, "fp": fp, "fn": fn,
        "TP": tp, "FP": fp, "FN": fn,
        "precision": precision,
        "recall": recall,
        "ap50": ap if iou_threshold == 0.5 else None,
        "map50": ap if iou_threshold == 0.5 else None,
        "ap_at_iou_threshold": ap,
        "per_class": {TARGET_CLASS: {
            "ground_truth_count": gt_count,
            "tp": tp, "fp": fp, "fn": fn,
            "precision": precision, "recall": recall,
            "ap_at_iou_threshold": ap,
            "ap50": ap if iou_threshold == 0.5 else None,
        }},
        "per_image": per_image,
        "ap_precision_recall_points": pr_points,
        "metadata": {
            "target_classes": [TARGET_CLASS],
            "confidence_threshold": confidence_threshold,
            "iou_threshold": iou_threshold,
            "bbox_format": "continuous original-image pixel xyxy; no +1 pixel area",
            "matching": "per image/class descending confidence; highest-IoU unmatched GT; one-to-one; IoU >= threshold",
            "confidence_tie_policy": "input detection index within image; sample_id then detection index globally",
            "ap_definition": "mean precision envelope at 101 recall levels 0,0.01,...,1; AP uses all supplied car candidates",
            "map_definition": "macro mean over the single target class car, so mAP equals car AP",
            "required_prediction_candidate_floor": 0.001,
            "candidate_floor_validation": "caller model config; not inferred from observed confidence values",
            "zero_gt_policy": "precision, recall and AP are null; FP counts remain available",
            "zero_prediction_policy": "with positive GT: precision=null, recall=0, AP=0",
            "ignored_non_target_detections": ignored_non_target,
            "annotation_policy": "positive boxes supplied by dataset; empty GT allowed only with VERIFIED_NEGATIVE",
            "benchmark_scope": "project small public subset; not official Open Images/COCO benchmark; not campus/aerial or real-flight validation",
            "external_annotation_boundary": "caller must resolve class descendants, GT duplicates, group/depiction/inside and license provenance before evaluation",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--confidence", type=float, default=0.25)
    parser.add_argument("--iou", type=float, default=0.5)
    args = parser.parse_args()
    predictions = json.loads(args.predictions.read_text(encoding="utf-8"))
    samples = json.loads(args.samples.read_text(encoding="utf-8"))
    print(json.dumps(evaluate(predictions, samples, args.confidence, args.iou),
                     ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
