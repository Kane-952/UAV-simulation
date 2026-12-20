"""Pair the proposed threshold change with the independently recorded review dispositions."""
from collections import Counter

from .common import ROOT, read_json, require
from .design import indexed
from .evaluate import evaluate
from .vision import CONFIG, PREDICTIONS, SAMPLES


def compare_with_review(candidate=0.35):
    pilot = read_json(SAMPLES)
    predictions = read_json(PREDICTIONS)
    reviews = indexed(read_json(ROOT / "evidence/vision/dispositions.json"), "detection_id")
    summary = read_json(ROOT / "evidence/vision/review.json")
    baseline = read_json(CONFIG)["confidence_threshold"]
    require(baseline < candidate <= 1, "Expected a stricter candidate threshold")
    metrics = evaluate(predictions, pilot, baseline, 0.5)
    matches = [item for image in metrics["per_image"] for item in image["prediction_matches"]]
    require(indexed(matches, "detection_id").keys() == reviews.keys(), "Review coverage mismatch")
    impact = []
    for match in matches:
        decision = reviews[match["detection_id"]]
        confidence = match["confidence"]
        require(decision["sample_id"] == match["sample_id"]
                and float(decision["confidence"]) == confidence, "Review identity mismatch")
        impact.append(dict(detection_id=match["detection_id"], confidence=round(confidence, 6),
                           box_match=match["status"], review=decision["detection_review_status"],
                           candidate_action="KEEP" if confidence >= candidate else "REMOVE"))
    require(Counter(row["review"] for row in impact) ==
            {k.upper(): summary[k] for k in ("confirmed", "rejected", "pending")},
            "Review total mismatch")
    return sorted(impact, key=lambda row: (row["candidate_action"] == "KEEP", row["detection_id"]))
