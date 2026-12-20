"""Join all accepted waypoint outputs to the three unique, independently labeled inputs."""
from .common import MISSION, ROOT, read_json, require
from .design import indexed
from .evaluate import box_iou, evaluate
from .vision import CONFIG, PREDICTIONS, SAMPLES


def verify_receipt(batch, sample, expected):
    require(batch["record_count"] == len(batch["results"]) == 1, "Expected one image")
    result = batch["results"][0]
    require(result["sample_id"] == sample["sample_id"] and result["image_sha256"] == sample["sha256"],
            "Different waypoint input")
    require(batch["detection_count"] == len(result["detections"]) == len(expected),
            "Different waypoint count")
    for actual, reference in zip(result["detections"], expected, strict=True):
        require(all(actual[k] == reference[k] for k in ("detection_id", "confidence", "bbox", "class_name")),
                "Waypoint prediction drift")


def compare():
    pilot, outputs = read_json(SAMPLES), read_json(PREDICTIONS)
    samples = indexed(pilot["samples"], "sample_id")
    results = indexed(outputs, "sample_id")
    points = read_json(MISSION)["waypoints"]
    require(len(points) == len({p["sample_id"] for p in points}) == 3, "Waypoint inputs")
    folders = sorted((ROOT / "evidence/runs").glob("*_inspection"))
    require(len(folders) == 3, "Missing repeats")
    baseline = read_json(CONFIG)["confidence_threshold"]
    rows = []
    for cutoff in (baseline, 0.20, 0.01):
        metrics = evaluate(outputs, pilot, cutoff, 0.50)
        detail = indexed(metrics["per_image"], "sample_id")
        for point in points:
            key, wp = point["sample_id"], point["id"]
            sample = samples[key]
            gt = sample["ground_truth"]
            require(len(gt) == 1, f"Expected one car label for {key}")
            candidates = results[key]["detections"]
            kept = [c for c in candidates if c["confidence"] >= cutoff]
            if cutoff == baseline:
                for run in folders:
                    verify_receipt(read_json(ROOT / "evidence/batches" / run.name / (wp+".json")),
                                   sample, kept)
            overlap = [(c["confidence"], box_iou(c["bbox"], gt[0]["bbox"])) for c in candidates]
            top, iou = max(overlap)
            match = max((conf for conf, value in overlap if value >= 0.5), default=None)
            one = detail[key]
            rows.append(dict(waypoint=wp, sample_id=key, threshold=cutoff,
                             matched_receipts=len(folders) if cutoff == baseline else "",
                             candidates=len(kept), tp=one["tp"], fp=one["fp"], fn=one["fn"],
                             top_score=round(top, 6), top_box_iou=round(iou, 6),
                             best_score_iou_ge_50=round(match, 6) if match is not None else "",
                             pilot_tp=metrics["tp"], pilot_fp=metrics["fp"], pilot_fn=metrics["fn"]))
    return rows


if __name__ == "__main__":
    from .common import csv_bytes
    print(csv_bytes(compare()).decode(), end="")
