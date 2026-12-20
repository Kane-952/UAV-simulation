"""Make a private, operator-completable receipt from the copied session and detections."""
import csv
import math
from datetime import datetime, timezone

from .capture import check, verify
from qualification.common import ROOT, read_json
from qualification.vision import CONFIG


def rows_for(info, report, measured_sizes, expected_hash):
    config = read_json(CONFIG)
    check(report.get("schema") == "bench-report/1" and report.get("session") == info["session"]
          and report.get("source") == info["source"]
          and report.get("recording") == info.get("recording"), "Report belongs to a different capture")
    check(report.get("model_sha256") == config["weights_sha256"]
          and report["confidence"] == config["confidence_threshold"], "Different model or threshold")
    check(isinstance(report.get("frames"), list) and len(report["frames"]) == len(info["frames"]) == 3,
          "Incomplete report")
    stamp = datetime.now(timezone.utc).date().isoformat()
    rows = []
    for frame, item, (width, height) in zip(info["frames"], report["frames"], measured_sizes, strict=True):
        check(all(frame[k] == item[k] for k in ("file", "station", "sha256")), "Wrong frame in report")
        check(item.get("image_size") == {"width": width, "height": height}, "Image dimensions differ")
        detections = item["detections"]
        check(isinstance(detections, list), "Invalid detection list")
        seen = set()
        for candidate in detections:
            key = candidate["detection_id"]
            score = candidate["confidence"]
            box = candidate["bbox"]
            check(key.startswith(frame["station"] + ":") and key not in seen, "Duplicate or misplaced box")
            seen.add(key)
            check(type(score) in (int, float) and report["confidence"] <= score <= 1
                  and candidate["class_id"] == 2 and candidate["class_name"] == "car", "Candidate mismatch")
            check(len(box) == 4 and all(math.isfinite(v) for v in box)
                  and 0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height, "Invalid box")
        rows.append(dict(session=info["session"], date=stamp, source=info["source"],
                         revision=info["schema"], station=frame["station"], width_px=width, height_px=height,
                         copy_verified="YES", decoded="YES", candidates=len(detections),
                         manifest_sha256=expected_hash, image_sha256=frame["sha256"],
                         recording_sha256=info.get("recording", {}).get("sha256", ""),
                         frame_index=info.get("recording", {}).get("indices", [""]*3)[len(rows)],
                         model_sha256=report["model_sha256"],
                         verdict="FILE REPLAY" if info["source"] in ("files", "video") else "PENDING REVIEW"))
    return rows


def create(folder, expected_hash):
    from PIL import Image
    data = verify(folder, decode=True, expected=expected_hash)
    sizes = []
    for frame in data["frames"]:
        with Image.open(folder / frame["file"]) as image:
            sizes.append(image.size[::-1] if image.getexif().get(274) in (5, 6, 7, 8) else image.size)
    rows = rows_for(data, read_json(folder / "detections.json"), sizes, expected_hash)
    header = (ROOT / "program/bench-form.csv").read_text(encoding="utf-8").strip().split(",")
    # Exclusive creation protects manual notes and any prior decision.
    with (folder / "bench-record.csv").open("x", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)
    return data
