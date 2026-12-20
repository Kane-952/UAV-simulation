"""Validate the handoff from one archived inspection batch to one waypoint."""
from .common import ROOT, read_json, require


def parse_batch(batch, flight, waypoint):
    """An empty detection list is valid. An empty batch is a contract violation."""
    require(isinstance(batch, dict) and batch.get("schema_version") == "inspection-result/1.0",
            "Unsupported result schema")
    results = batch.get("results")
    require(isinstance(results, list) and len(results) == 1, "Expected exactly one result")
    require(type(batch.get("record_count")) is int and batch["record_count"] == 1,
            "Invalid record count")
    item = results[0]
    require(isinstance(item, dict) and item.get("schema_version") == batch["schema_version"],
            "Record schema mismatch")
    require(item.get("sample_id") == waypoint["sample_id"], "Sample ID mismatch")
    require(item.get("run_id") == f"{flight}:{waypoint['id']}", "Run ID mismatch")
    context = item.get("workflow_context")
    require(isinstance(context, dict) and context.get("waypoint_id") == waypoint["id"]
            and context.get("flight_run_id") == flight, "Workflow identity mismatch")
    require(context.get("mission_source") == "PX4_SITL"
            and context.get("ai_source") == "INDEPENDENT_PUBLIC_SAMPLE"
            and context.get("gazebo_camera_capture") is False
            and context.get("sensor_synchronized") is False, "Source mismatch")
    detections = item.get("detections")
    require(isinstance(detections, list) and all(isinstance(d, dict) for d in detections),
            "Malformed detections")
    require(type(batch.get("detection_count")) is int
            and batch["detection_count"] == len(detections), "Detection count mismatch")
    require(item.get("review_status") == "PENDING", "Unexpected review state")
    return item


def check_completion(flight, waypoint, trigger, completion):
    """Join both event payloads and the batch to the mission configuration."""
    batch = read_json(ROOT / "evidence/batches" / flight / (waypoint["id"] + ".json"))
    item = parse_batch(batch, flight, waypoint)
    for payload in (trigger, completion):
        require(payload.get("waypoint_id") == waypoint["id"]
                and payload.get("sample_id") == item["sample_id"]
                and payload.get("MISSION_SOURCE") == "PX4_SITL"
                and payload.get("AI_SOURCE") == "INDEPENDENT_PUBLIC_SAMPLE",
                "Event identity or source mismatch")
    count = completion.get("candidate_count")
    require(type(count) is int and count == len(item["detections"])
            and completion.get("review_status") == item["review_status"],
            "Completion disagrees with batch")
    return count
