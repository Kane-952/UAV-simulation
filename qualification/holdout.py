"""Prepare a disjoint candidate list for CR-01 using local Open Images metadata."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from .common import ROOT, read_json, require
from .evaluate import box_iou
from .vision import SAMPLES

PROPOSAL = ROOT / "evidence/vision/holdout.json"
CAR = "/m/0k4j"
SEED = "CR-01-v1"


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def prepare(folder):
    pilot = read_json(SAMPLES)
    labels = set(pilot["open_images_car_and_descendant_labels"])
    metadata = {item["ImageID"]: item for item in rows(folder / "metadata.csv")}
    used = {item["sample_id"] for item in pilot["samples"]}
    fields = ("AuthorProfileURL", "OriginalLandingURL", "OriginalMD5")
    taken = {f: {metadata[sid][f] for sid in used} for f in fields}
    positive, negative, tagged = set(), set(), set()
    for row in rows(folder / "human_labels.csv"):
        if row["LabelName"] in labels and row["Confidence"] == "1":
            tagged.add(row["ImageID"])
        if row["LabelName"] == CAR and row["Confidence"] in ("0", "1"):
            (positive if row["Confidence"] == "1" else negative).add(row["ImageID"])
    boxes, excluded = defaultdict(list), set()
    for row in rows(folder / "boxes.csv"):
        if row["LabelName"] not in labels:
            continue
        sid = row["ImageID"]
        if any(row[k] != "0" for k in ("IsGroupOf", "IsInside", "IsDepiction")):
            excluded.add(sid)
            continue
        box = [float(row[k]) for k in ("XMin", "YMin", "XMax", "YMax")]
        require(0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1, "Invalid label")
        if not any(box_iou(b, box) >= .98 for b in boxes[sid]):
            boxes[sid].append(box)

    selected = []
    for group, pool, limit in (("positive", positive - negative, 60),
                               ("verified_negative", negative - tagged, 40)):
        count = 0
        for sid in sorted(pool - used - excluded,
                          key=lambda key: hashlib.sha256((SEED + key).encode()).digest()):
            row = metadata.get(sid)
            if not row or any(not row[f] or row[f] in taken[f] for f in fields):
                continue
            if row["Rotation"] not in ("0", "0.0") or "creativecommons.org/licenses/by/2.0" not in row["License"]:
                continue
            gt = boxes.get(sid, [])
            if (group == "positive") != bool(gt) or len(gt) > 20:
                continue
            for f in fields:
                taken[f].add(row[f])
            selected.append(dict(sample_id=sid, group=group, boxes_xyxy_normalized=gt))
            count += 1
            if count == limit:
                break
        require(count == limit, f"Not enough eligible {group} candidates")
    return dict(seed=SEED, status="METADATA ONLY", annotations="Open Images, Google LLC, CC BY 4.0",
                input_sha256={f: hashlib.sha256((folder / f).read_bytes()).hexdigest()
                              for f in ("metadata.csv", "boxes.csv", "human_labels.csv")},
                candidates=selected)


def validate(proposal):
    candidates = proposal["candidates"]
    ids = {s["sample_id"] for s in candidates}
    pilot_ids = {s["sample_id"] for s in read_json(SAMPLES)["samples"]}
    require(len(ids) == len(candidates) == 100 and ids.isdisjoint(pilot_ids), "Duplicate or pilot ID")
    require(Counter(x["group"] for x in candidates) == {"positive": 60, "verified_negative": 40},
            "Unexpected label split")
    for item in candidates:
        boxes = item["boxes_xyxy_normalized"]
        require(bool(boxes) == (item["group"] == "positive"), "Label mismatch")
        require(all(0 <= x < u <= 1 and 0 <= y < v <= 1 for x, y, u, v in boxes), "Invalid box")
    return sum(len(s["boxes_xyxy_normalized"]) for s in candidates)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, help="Rebuild and compare from the three source CSVs")
    args = parser.parse_args()
    data = read_json(PROPOSAL)
    if args.raw:
        require(prepare(args.raw) == data, "Proposal differs from the archived selection")
    print("100 candidate IDs, 0 pilot IDs reused, boxes:", validate(data))
