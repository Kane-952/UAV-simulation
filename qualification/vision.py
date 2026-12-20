"""Re-score archived predictions offline or repeat the CPU inference with local assets."""
import argparse
from hashlib import sha256
from pathlib import Path

from .common import ROOT, read_json, require
from .evaluate import evaluate

CONFIG = ROOT / "configs/vision.json"
SAMPLES = ROOT / "evidence/vision/samples.json"
PREDICTIONS = ROOT / "evidence/vision/predictions.json"


def compare(predictions=None):
    if predictions is None:
        predictions = read_json(PREDICTIONS)
    samples = read_json(SAMPLES)
    require(len(samples["samples"]) == 20, "Image set changed")
    rows = []
    for threshold in (0.10, 0.20, 0.25, 0.35, 0.50):
        metrics = evaluate(predictions, samples, threshold, 0.50)
        require(metrics["candidate_prediction_count"] == 411 and metrics["ground_truth_count"] == 18,
                "Vision input changed")
        rows.append(dict(confidence=threshold, candidates=metrics["prediction_count_at_threshold"],
                         tp=metrics["tp"], fp=metrics["fp"], fn=metrics["fn"],
                         precision=round(metrics["precision"], 6), recall=round(metrics["recall"], 6),
                         ap50_all_candidates=round(metrics["ap50"], 8)))
    return rows


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def rerun(model, images):
    cfg = read_json(CONFIG)
    require(fingerprint(model) == cfg["weights_sha256"], "Unexpected ONNX artifact")
    samples = read_json(SAMPLES)["samples"]
    paths = [images / Path(s["image_path"]).name for s in samples]
    for path, sample in zip(paths, samples, strict=True):
        require(fingerprint(path) == sample["sha256"], f"Image drift: {path.name}")
    from .inference import InspectionEngine
    engine = InspectionEngine(CONFIG, weights=model.resolve())
    predictions = [engine.inspect_image(p.resolve(), s["sample_id"],
                                        confidence_threshold=cfg["evaluation_confidence_floor"])
                   for p, s in zip(paths, samples, strict=True)]
    # Keep the frozen benchmark untouched, including on failure.
    measured = compare(predictions)
    require(measured == compare(), "Recomputed metrics differ from the archive")
    return measured


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--images", type=Path)
    options = parser.parse_args()
    if bool(options.model) != bool(options.images):
        parser.error("Provide both --model and --images or neither")
    try:
        data = rerun(options.model, options.images) if options.model else compare()
        print("CPU inference matched" if options.model else "Archived predictions")
        for row in data:
            print(row)
    except (OSError, ValueError, ImportError) as exc:
        parser.error(str(exc))
