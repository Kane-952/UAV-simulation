"""CPU detector and result validation for archived images and new bench sessions.

Model reference https://github.com/ultralytics/yolov5/tree/v7.0
Runtime reference https://onnxruntime.ai/docs/api/python/api_summary.html
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image, ImageOps, __version__ as pillow_version


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = "inspection-result/1.0"
REVIEW_STATES = {"PENDING", "CONFIRMED", "REJECTED"}
RESULT_FIELDS = {"sample_id", "image_path", "timestamp", "detections", "reviewed", "review_status"}


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def project_path(value: str | Path) -> Path:
    path = Path(value)
    return path.resolve() if path.is_absolute() else (PROJECT_ROOT / path).resolve()


def artifact_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return path.name


def read_config(config_path: str | Path = "configs/vision.json") -> tuple[dict, Path]:
    path = project_path(config_path)
    with path.open(encoding="utf-8") as stream:
        config = json.load(stream)
    required = {"model_id", "weights_path", "input_size", "target_classes", "confidence_threshold",
                "evaluation_confidence_floor", "nms_iou_threshold", "max_detections", "run_id"}
    missing = required - config.keys()
    if missing:
        raise ValueError(f"Missing AI configuration fields: {sorted(missing)}")
    if not isinstance(config["input_size"], int) or config["input_size"] <= 0:
        raise ValueError("input_size must be a positive integer")
    if not isinstance(config["max_detections"], int) or config["max_detections"] <= 0:
        raise ValueError("max_detections must be a positive integer")
    for field in ("confidence_threshold", "evaluation_confidence_floor", "nms_iou_threshold"):
        number = float(config[field])
        if not math.isfinite(number) or not 0 <= number <= 1:
            raise ValueError(f"{field} must lie in [0, 1]")
    targets = config["target_classes"]
    if not isinstance(targets, dict) or not targets:
        raise ValueError("target_classes must be a nonempty mapping from COCO class IDs to names")
    for class_id, name in targets.items():
        if not 0 <= int(class_id) < 80 or not isinstance(name, str) or not name.strip():
            raise ValueError("target_classes must contain valid COCO-80 IDs and nonempty names")
    if not str(config["run_id"]).strip() or not str(config["model_id"]).strip():
        raise ValueError("model_id and run_id cannot be empty")
    return config, path


def letterbox(image: Image.Image, input_size: int) -> tuple[np.ndarray, dict]:
    """RGB float32 / 255 NCHW, square letterbox with 114 fill and fixed canvas.

    Pillow BILINEAR is deliberately fixed and recorded. It is not claimed to be
    byte-identical to OpenCV's INTER_LINEAR implementation used by upstream code.
    """
    image = image.convert("RGB")
    width, height = image.size
    if width <= 0 or height <= 0:
        raise ValueError("Image dimensions must be positive")
    scale = min(input_size / width, input_size / height)
    resized_width = max(1, round(width * scale))
    resized_height = max(1, round(height * scale))
    left = (input_size - resized_width) // 2
    top = (input_size - resized_height) // 2
    canvas = Image.new("RGB", (input_size, input_size), (114, 114, 114))
    canvas.paste(image.resize((resized_width, resized_height), Image.Resampling.BILINEAR), (left, top))
    data = np.asarray(canvas, dtype=np.float32) / np.float32(255.0)
    tensor = np.ascontiguousarray(data.transpose(2, 0, 1)[None])
    geometry = {"original_width": width, "original_height": height, "input_size": input_size,
                "scale": scale, "pad_left": left, "pad_top": top,
                "resized_width": resized_width, "resized_height": resized_height,
                "interpolation": "Pillow BILINEAR", "fill_rgb": [114, 114, 114], "auto": False}
    return tensor, geometry


def box_iou(one: Sequence[float], many: np.ndarray) -> np.ndarray:
    boxes = np.asarray(many, dtype=np.float64).reshape(-1, 4)
    reference = np.asarray(one, dtype=np.float64)
    low = np.maximum(reference[:2], boxes[:, :2])
    high = np.minimum(reference[2:], boxes[:, 2:])
    intersection = np.prod(np.maximum(high - low, 0), axis=1)
    reference_area = np.prod(np.maximum(reference[2:] - reference[:2], 0))
    areas = np.prod(np.maximum(boxes[:, 2:] - boxes[:, :2], 0), axis=1)
    union = reference_area + areas - intersection
    return np.divide(intersection, union, out=np.zeros_like(intersection), where=union > 0)


def non_maximum_suppression(boxes: np.ndarray, scores: np.ndarray, classes: np.ndarray,
                            iou_threshold: float, max_detections: int) -> list[int]:
    """Greedy confidence ordering; only boxes in the same class suppress one another."""
    order = np.argsort(-scores, kind="stable")
    kept: list[int] = []
    while len(order) and len(kept) < max_detections:
        current = int(order[0])
        kept.append(current)
        remaining = order[1:]
        same_class = classes[remaining] == classes[current]
        overlap = box_iou(boxes[current], boxes[remaining])
        order = remaining[~(same_class & (overlap > iou_threshold))]
    return kept


def restore_box(box: Sequence[float], geometry: dict) -> list[float]:
    """Inverse letterbox into clipped original-image xyxy pixel coordinates."""
    restored = np.asarray(box, dtype=np.float64).copy()
    restored[[0, 2]] = (restored[[0, 2]] - geometry["pad_left"]) / geometry["scale"]
    restored[[1, 3]] = (restored[[1, 3]] - geometry["pad_top"]) / geometry["scale"]
    restored[[0, 2]] = np.clip(restored[[0, 2]], 0, geometry["original_width"])
    restored[[1, 3]] = np.clip(restored[[1, 3]], 0, geometry["original_height"])
    return restored.tolist()


def predictions_to_detections(output: np.ndarray, geometry: dict, target_classes: dict,
                              confidence_threshold: float, iou_threshold: float,
                              max_detections: int, sample_id: str) -> list[dict]:
    # The official release asset can use FP16. Compute score products, box
    # arithmetic and suppression in FP32 independently of its storage dtype.
    values = np.asarray(output, dtype=np.float32)
    if values.ndim != 3 or values.shape[0] != 1 or values.shape[2] != 85:
        raise ValueError(f"Expected YOLOv5 COCO output [1,N,85], received {values.shape}")
    rows = values[0]
    if not np.isfinite(rows).all():
        raise ValueError("Model output contains NaN or infinity")
    targets = {int(key): name for key, name in target_classes.items()}
    classes = rows[:, 5:].argmax(axis=1)
    scores = rows[:, 4] * rows[np.arange(len(rows)), classes + 5]
    select = np.isin(classes, list(targets)) & (scores >= confidence_threshold)
    select &= (rows[:, 2] > 0) & (rows[:, 3] > 0)
    chosen = rows[select]
    scores, classes = scores[select], classes[select]
    if np.any(scores > 1) or np.any(scores < 0):
        raise ValueError("Objectness × class probability must lie in [0, 1]")
    boxes = np.empty((len(chosen), 4), dtype=np.float64)
    boxes[:, :2] = chosen[:, :2] - chosen[:, 2:4] / 2
    boxes[:, 2:] = chosen[:, :2] + chosen[:, 2:4] / 2
    kept = non_maximum_suppression(boxes, scores, classes, iou_threshold, max_detections)
    detections = []
    for index in kept:
        bbox = restore_box(boxes[index], geometry)
        if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
            continue
        detections.append({"detection_id": f"{sample_id}:d{len(detections) + 1:03d}",
                           "class_id": int(classes[index]), "class_name": targets[int(classes[index])],
                           "confidence": float(scores[index]), "bbox": bbox,
                           "bbox_format": "xyxy_pixels_original_image",
                           "review_status": "PENDING", "review_history": []})
    return detections


class InspectionEngine:
    """An actual CPU ONNX Runtime session with independently recorded model I/O."""

    def __init__(self, config_path: str | Path = "configs/vision.json", *, weights=None):
        self.config, self.config_path = read_config(config_path)
        self.weights_path = project_path(weights or self.config["weights_path"])
        if not self.weights_path.is_file():
            raise FileNotFoundError(f"Model weights missing: {self.weights_path}")
        import onnxruntime as ort  # Runtime is supplied locally by the project owner.

        options = ort.SessionOptions()
        options.intra_op_num_threads = int(self.config.get("intra_op_num_threads", 2))
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(self.weights_path), sess_options=options,
                                            providers=["CPUExecutionProvider"])
        inputs, outputs = self.session.get_inputs(), self.session.get_outputs()
        if len(inputs) != 1 or len(outputs) != 1:
            raise ValueError("This interface requires exactly one input and one output")
        self.input_name, self.output_name = inputs[0].name, outputs[0].name
        input_types = {"tensor(float)": np.float32, "tensor(float16)": np.float16}
        if inputs[0].type not in input_types:
            raise ValueError(f"Expected floating-point model input; received {inputs[0].type}")
        self.input_dtype = input_types[inputs[0].type]
        if outputs[0].type not in input_types:
            raise ValueError(f"Expected floating-point model output; received {outputs[0].type}")
        expected = [1, 3, self.config["input_size"], self.config["input_size"]]
        if len(inputs[0].shape) != 4:
            raise ValueError(f"Expected NCHW model input; received {inputs[0].shape}")
        for actual, desired in zip(inputs[0].shape, expected):
            if isinstance(actual, int) and actual != desired:
                raise ValueError(f"Model input shape {inputs[0].shape} disagrees with configured {expected}")
        self.model_io = {
            "model_id": self.config["model_id"], "weights_path": artifact_path(self.weights_path),
            "weights_sha256": file_sha256(self.weights_path),
            "configuration_path": artifact_path(self.config_path),
            "configuration_sha256": file_sha256(self.config_path),
            "input": {"name": inputs[0].name, "shape": inputs[0].shape, "dtype": inputs[0].type},
            "output": {"name": outputs[0].name, "shape": outputs[0].shape, "dtype": outputs[0].type},
            "runtime": "ONNX Runtime", "runtime_version": ort.__version__,
            "providers": self.session.get_providers(), "numpy_version": np.__version__,
            "pillow_version": pillow_version,
            "preprocessing": "RGB float32/255 NCHW; cast to actual model input dtype; square 114 letterbox; Pillow BILINEAR",
            "normalization_dtype": "float32", "postprocessing_dtype": "float32",
            "detection_layout": "[cx,cy,w,h,objectness,80 class scores]; best class; objectness × class score; class-aware NMS",
            "model_reference": "https://github.com/ultralytics/yolov5/releases/tag/v7.0",
        }
        self.model_info = self.model_io  # Convenience alias for the run manifest.

    def inspect_image(self, image_path: str | Path, sample_id: str,
                      confidence_threshold: float | None = None) -> dict:
        if not isinstance(sample_id, str) or not sample_id.strip():
            raise ValueError("sample_id must be a nonempty string")
        threshold = self.config["confidence_threshold"] if confidence_threshold is None else confidence_threshold
        threshold = float(threshold)
        if not math.isfinite(threshold) or not 0 <= threshold <= 1:
            raise ValueError("Effective confidence threshold must lie in [0, 1]")
        path = project_path(image_path)
        if not path.is_file():
            raise FileNotFoundError(path)
        with Image.open(path) as source:
            # Apply EXIF display orientation and explicitly record this transform.
            image = ImageOps.exif_transpose(source).convert("RGB")
        tensor, geometry = letterbox(image, self.config["input_size"])
        tensor = np.ascontiguousarray(tensor.astype(self.input_dtype, copy=False))
        started = utc_timestamp()
        clock_start = time.perf_counter()
        output = self.session.run([self.output_name], {self.input_name: tensor})[0]
        inference_seconds = time.perf_counter() - clock_start
        detections = predictions_to_detections(
            output, geometry, self.config["target_classes"], threshold,
            self.config["nms_iou_threshold"], self.config["max_detections"], sample_id)
        result = {
            "schema_version": SCHEMA_VERSION, "sample_id": sample_id,
            "image_path": artifact_path(path), "image_sha256": file_sha256(path),
            "timestamp": started, "timestamp_semantics": "actual inference start UTC; acquisition time unknown",
            "detections": detections, "reviewed": False, "review_status": "PENDING", "review_history": [],
            "run_id": self.config["run_id"], "evidence_type": "REAL SOFTWARE RESULT",
            "inspection_fact_status": "AI CANDIDATE; HUMAN REVIEW PENDING",
            "model": copy.deepcopy(self.model_io),
            "thresholds": {"confidence": threshold, "nms_iou": self.config["nms_iou_threshold"],
                           "max_detections": self.config["max_detections"]},
            "image_size": {"width": image.width, "height": image.height},
            "preprocessing": geometry | {"exif_orientation_applied": True},
            "actual_input_shape": list(tensor.shape), "actual_input_dtype": str(tensor.dtype),
            "actual_output_shape": list(output.shape), "actual_output_dtype": str(output.dtype),
            "postprocessing_dtype": "float32",
            "inference_seconds": inference_seconds,
        }
        validate_result(result)
        return result


def validate_result(result: dict) -> None:
    missing = RESULT_FIELDS - result.keys()
    if missing:
        raise ValueError(f"Missing InspectionResult fields: {sorted(missing)}")
    if not isinstance(result["sample_id"], str) or not result["sample_id"].strip():
        raise ValueError("Empty sample_id")
    if result["review_status"] not in REVIEW_STATES or not isinstance(result["reviewed"], bool):
        raise ValueError("Invalid result review state")
    ids = set()
    for detection in result["detections"]:
        for required in ("detection_id", "class_name", "confidence", "bbox", "review_status"):
            if required not in detection:
                raise ValueError(f"Missing Detection field: {required}")
        if detection["detection_id"] in ids:
            raise ValueError("Duplicate detection_id within image")
        ids.add(detection["detection_id"])
        score = float(detection["confidence"])
        if not math.isfinite(score) or not 0 <= score <= 1:
            raise ValueError("Detection confidence must lie in [0, 1]")
        box = detection["bbox"]
        if len(box) != 4 or not all(math.isfinite(float(value)) for value in box):
            raise ValueError("bbox must contain four finite coordinates")
        if box[2] <= box[0] or box[3] <= box[1]:
            raise ValueError("bbox must have positive width and height")
        if detection["review_status"] not in REVIEW_STATES:
            raise ValueError("Invalid detection review state")
        if detection["review_status"] != "PENDING" and not detection.get("review_history"):
            raise ValueError("A reviewed detection requires a human review history")
    pending = any(item["review_status"] == "PENDING" for item in result["detections"])
    if pending and (result["reviewed"] or result["review_status"] != "PENDING"):
        raise ValueError("Pending candidates cannot become reviewed inspection facts")
    if not result["detections"] and result["reviewed"] and not result.get("review_history"):
        raise ValueError("A reviewed zero-detection image requires image-level human review history")
