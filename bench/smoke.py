"""Replay the three pilot images through the bench pipeline without a camera."""
import argparse
import json
from pathlib import Path

from .capture import capture, check
from .report import make_report
from qualification.common import ROOT, MISSION, read_json
from qualification.vision import SAMPLES


def benchmark(images, model, out):
    points = read_json(MISSION)["waypoints"]
    index = {row["sample_id"]: row for row in read_json(SAMPLES)["samples"]}
    samples = [index[p["sample_id"]] for p in points]
    paths = [images / Path(sample["image_path"]).name for sample in samples]
    manifest = capture(out, "files", files=paths)
    check([f["sha256"] for f in manifest["frames"]] == [s["sha256"] for s in samples],
          "Pilot image fingerprints differ")
    report = make_report(out, model)
    counts = [len(row["detections"]) for row in report["frames"]]
    trials = sorted((ROOT / "evidence/runs").glob("run_*_inspection"))
    check(len(trials) == 3, "Missing accepted missions")
    for run in trials:
        expected = [read_json(ROOT / "evidence/batches" / run.name / (p["id"] + ".json"))
                    for p in points]
        check(counts == [b["detection_count"] for b in expected], "Candidate count drift")
        for frame, batch in zip(report["frames"], expected, strict=True):
            check(frame["sha256"] == batch["results"][0]["image_sha256"], "Source frame mismatch")
    return dict(source="files", pilot_images=len(samples), detector_sha256=report["model_sha256"],
                candidate_counts=counts, matching_missions=len(trials))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", required=True, type=Path)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.images, args.model, args.out), indent=2))
