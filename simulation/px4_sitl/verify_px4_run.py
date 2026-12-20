"""Independently check recorded PX4 SITL telemetry, not a script exit code.

This verifier never connects to PX4 or sends commands.  ``PASS`` means the
logged MAVSDK/PX4 state sequence satisfies the configured software-in-loop
checks.  It does not validate aircraft hardware, project airframe dynamics,
structural strength, propulsion or physical endurance.  Safety stimuli remain
SIMULATED SAFETY INPUT even when the consequent RTL is observed in PX4 SITL.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCENARIOS = {"smoke", "inspection", "ai_failure", "low_energy"}
REQUIRED_FIELDS = (
    "timestamp_utc", "elapsed_s", "latitude_deg", "longitude_deg",
    "relative_altitude_m", "absolute_altitude_m", "north_m", "east_m",
    "down_m", "vnorth_m_s", "veast_m_s", "vdown_m_s", "flight_mode",
    "armed", "in_air", "battery_remaining_fraction", "mission_state",
    "connection_state", "health_global_position_ok", "health_local_position_ok",
    "health_home_position_ok",
)
NUMERIC_FIELDS = (
    "elapsed_s", "latitude_deg", "longitude_deg", "relative_altitude_m",
    "absolute_altitude_m", "north_m", "east_m", "down_m", "vnorth_m_s",
    "veast_m_s", "vdown_m_s", "battery_remaining_fraction",
)
BOOL_FIELDS = (
    "armed", "in_air", "connection_state", "health_global_position_ok",
    "health_local_position_ok", "health_home_position_ok",
)
AGE_ALIASES = {
    "position": ("position_age_s",),
    "local_position": ("local_position_age_s", "position_velocity_age_s"),
    "velocity": ("velocity_age_s", "position_velocity_age_s"),
    "flight_mode": ("flight_mode_age_s",),
    "armed": ("armed_age_s",),
    "in_air": ("in_air_age_s",),
    "battery": ("battery_age_s",),
    "connection": ("connection_age_s", "connection_state_age_s"),
    "health": ("health_age_s",),
}
EXPECTED_AGE_SOURCES = {
    **{f"{stream}_age_s": "SUBSCRIPTION_RECEIPT_AGE"
       for stream in ("position", "local_position", "velocity", "battery", "health")},
    **{f"{stream}_age_s": "GETTER_READ_AGE_NON_RECEIPT"
       for stream in ("armed", "in_air", "flight_mode", "connection")},
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value: Any) -> float | None:
    try:
        parsed = float(value)
    except (ValueError, TypeError):
        return None
    return parsed if math.isfinite(parsed) else None


def boolean(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "1", "connected"}:
        return True
    if text in {"false", "0", "disconnected"}:
        return False
    return None


def timestamp(value: Any) -> datetime | None:
    try:
        result = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if result.tzinfo is None:
            return None
        return result.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def find_file(run_dir: Path, names: tuple[str, ...]) -> Path:
    for name in names:
        path = run_dir / name
        if path.is_file():
            return path
    raise FileNotFoundError(f"Missing run evidence: one of {', '.join(names)}")


def read_csv(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)
        return rows, list(reader.fieldnames or [])


def normalize_telemetry(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for sequence, original in enumerate(rows):
        row = dict(original)
        row["_sequence"] = sequence
        row["_timestamp"] = timestamp(row.get("timestamp_utc"))
        for key in NUMERIC_FIELDS:
            row[key] = number(row.get(key))
        for key in BOOL_FIELDS:
            row[key] = boolean(row.get(key))
        row["flight_mode"] = str(row.get("flight_mode", "")).strip().upper().removeprefix("FLIGHTMODE.")
        row["_ages"] = {
            stream: next((number(row.get(key)) for key in aliases if number(row.get(key)) is not None), None)
            for stream, aliases in AGE_ALIASES.items()
        }
        result.append(row)
    return result


def normalize_events(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = []
    for index, original in enumerate(rows):
        try:
            payload = json.loads(original.get("payload_json", "") or "{}")
            if not isinstance(payload, dict):
                payload = {"_invalid_payload": True}
        except json.JSONDecodeError:
            payload = {"_invalid_payload": True}
        result.append({
            **original, "_sequence": index, "_timestamp": timestamp(original.get("timestamp_utc")),
            "elapsed_s": number(original.get("elapsed_s")),
            "event": str(original.get("event", "")).strip().upper(), "payload": payload,
        })
    return result


def fresh(row: dict[str, Any], maximum_age: float, include_health: bool = False) -> bool:
    if any(row.get(key) is None for key in NUMERIC_FIELDS):
        return False
    if any(row.get(key) is None for key in ("armed", "in_air", "connection_state")):
        return False
    if row["_timestamp"] is None or row["flight_mode"] in {"", "UNKNOWN", "NONE"}:
        return False
    streams = list(AGE_ALIASES) if include_health else [key for key in AGE_ALIASES if key != "health"]
    return all(row["_ages"][key] is not None and 0 <= row["_ages"][key] <= maximum_age for key in streams)


def _longest_interval(rows: list[dict[str, Any]], predicate, max_gap: float) -> dict[str, Any]:
    """Measure continuous qualifying telemetry; gaps cannot count as dwell."""
    best = {"duration_s": 0.0, "start_s": None, "end_s": None, "sample_count": 0}
    start = previous = None
    count = 0
    for row in rows:
        elapsed = row["elapsed_s"]
        if elapsed is None or not predicate(row):
            start = previous = None
            count = 0
            continue
        if previous is None or elapsed - previous > max_gap or elapsed <= previous:
            start, count = elapsed, 1
        else:
            count += 1
        previous = elapsed
        duration = elapsed - start
        if duration >= best["duration_s"]:
            best = {"duration_s": duration, "start_s": start, "end_s": elapsed, "sample_count": count}
    return best


def _config(value: dict[str, Any] | str | Path) -> tuple[dict[str, Any], str | None]:
    if isinstance(value, dict):
        return value, None
    path = Path(value)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError("Mission config must be a JSON-compatible YAML object")
    return data, sha256(path)


def verify_run(run_dir: str | Path, config: dict[str, Any] | str | Path, scenario: str | None = None) -> dict[str, Any]:
    """Return a deterministic evidence assessment; no files are modified."""
    run_dir = Path(run_dir).resolve()
    cfg, cfg_hash = _config(config)
    checks: list[dict[str, Any]] = []

    def check(name: str, passed: bool, detail: Any) -> None:
        checks.append({"check": name, "passed": bool(passed), "detail": detail})

    telemetry_path = find_file(run_dir, ("telemetry.csv", "px4_mission_telemetry.csv"))
    events_path = find_file(run_dir, ("events.csv", "px4_mission_events.csv"))
    raw_telemetry, columns = read_csv(telemetry_path)
    raw_events, event_columns = read_csv(events_path)
    rows, events = normalize_telemetry(raw_telemetry), normalize_events(raw_events)
    metadata = {}
    metadata_path = next((run_dir / name for name in ("run_metadata.json", "metadata.json") if (run_dir / name).is_file()), None)
    if metadata_path is not None:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8-sig"))
    scenario = scenario or metadata.get("scenario")
    if scenario not in SCENARIOS:
        raise ValueError(f"Scenario must be one of {sorted(SCENARIOS)}; got {scenario!r}")
    verification = cfg.get("verification", {})
    age = float(cfg.get("telemetry_max_age_s", 3.0))
    max_gap = float(verification.get("max_sample_gap_s", 3.0))
    min_samples = int(verification.get("min_samples", 20))
    target_alt = float(cfg["takeoff_altitude_m"])
    takeoff_min = target_alt * float(verification.get("takeoff_min_altitude_fraction", 0.75))
    xy_tol = float(cfg.get("waypoint_tolerance_m", 2.0))
    z_tol = float(cfg.get("altitude_tolerance_m", 1.5))
    home_tol = float(cfg.get("home_tolerance_m", 3.0))
    landed_max = float(cfg.get("landed_altitude_max_m", 0.8))
    sample_interval = float(cfg.get("sample_interval_s", 0.2))
    dwell_slack = min(sample_interval * 2, 0.5)
    event_by_name: dict[str, list[dict[str, Any]]] = {}
    for event in events:
        event_by_name.setdefault(event["event"], []).append(event)

    def event_exists(name: str, after: float | None = None, before: float | None = None) -> bool:
        return any(item["elapsed_s"] is not None and (after is None or item["elapsed_s"] >= after) and
                   (before is None or item["elapsed_s"] <= before) and not item["payload"].get("_invalid_payload")
                   for item in event_by_name.get(name, []))

    def first_event(name: str) -> float | None:
        return next((item["elapsed_s"] for item in event_by_name.get(name, []) if item["elapsed_s"] is not None), None)

    provenance_path = run_dir / "telemetry_provenance.json"
    provenance = {}
    provenance_error = None
    try:
        if provenance_path.is_file():
            provenance = json.loads(provenance_path.read_text(encoding="utf-8-sig"))
        if not isinstance(provenance, dict):
            raise ValueError("Telemetry provenance must be a JSON object")
    except (ValueError, OSError) as exc:
        provenance_error = type(exc).__name__
        provenance = {}
    age_sources = provenance.get("telemetry_freshness_sources", {})
    source_mapping_ok = isinstance(age_sources, dict) and all(age_sources.get(key) == value for key, value in EXPECTED_AGE_SOURCES.items())
    logged_provenance = event_by_name.get("TELEMETRY_LOGGER_STARTED", [])
    event_source_matches = any(item["payload"].get("telemetry_freshness_sources") == age_sources for item in logged_provenance)
    getter_semantics_ok = "state_freshness_method" in columns and bool(rows) and all(
        row.get("state_freshness_method") == "SDK_CACHED_STATE_GETTER_OBSERVATION" for row in rows)
    check("telemetry_freshness_sources_distinguished", provenance_error is None and source_mapping_ok and event_source_matches and
          getter_semantics_ok and provenance.get("no_assumed_health") is True and provenance.get("no_interpolation_or_gap_fill") is True,
          {"source_file": provenance_path.name, "error": provenance_error, "source_mapping": age_sources,
           "expected_mapping": EXPECTED_AGE_SOURCES, "logger_event_matches": event_source_matches,
           "cached_getter_semantics_explicit": getter_semantics_ok,
           "limitation": "Motion/battery/health ages are SDK callback receipt ages. Armed/in-air/mode/connection getter read ages are NOT MAVLink packet receipt ages."})

    check("telemetry_schema", all(key in columns for key in REQUIRED_FIELDS), {"missing": [key for key in REQUIRED_FIELDS if key not in columns]})
    check("freshness_schema", all(any(key in columns for key in aliases) for aliases in AGE_ALIASES.values()),
          {"missing_streams": [stream for stream, aliases in AGE_ALIASES.items() if not any(key in columns for key in aliases)]})
    check("event_schema", all(key in event_columns for key in ("timestamp_utc", "elapsed_s", "event", "payload_json")), {"columns": event_columns})
    check("run_provenance", metadata.get("mission_source") == "PX4_SITL" and metadata.get("transport") == "MAVSDK" and
          metadata.get("coordinate_frame") == "HOME_RELATIVE_NED" and metadata.get("scenario") == scenario,
          {"metadata_file": metadata_path.name if metadata_path else None, "mission_source": metadata.get("mission_source"),
           "transport": metadata.get("transport"), "coordinate_frame": metadata.get("coordinate_frame"), "scenario": metadata.get("scenario"),
           "gazebo_model": metadata.get("gazebo_model"), "limitation": "Model identification is recorded provenance, not project-airframe dynamics validation."})
    check("telemetry_samples", len(rows) >= min_samples, {"actual": len(rows), "minimum": min_samples})
    telemetry_times = [row["elapsed_s"] for row in rows]
    utc_times = [row["_timestamp"] for row in rows]
    times_valid = bool(rows) and all(value is not None and value >= 0 for value in telemetry_times) and all(value is not None for value in utc_times)
    # Flight/event order uses the logger's monotonic elapsed clock.  UTC remains
    # unmodified evidence: host wall-clock synchronization can move it backwards
    # while elapsed time, real subscription receipt ages and sample gaps remain
    # ordered.  A separate bounded UTC/elapsed drift check below still applies.
    times_increasing = times_valid and all(b > a for a, b in zip(telemetry_times, telemetry_times[1:]))
    utc_steps = [(b - a).total_seconds() for a, b in zip(utc_times, utc_times[1:])
                 if a is not None and b is not None]
    utc_backwards = [{"previous_row": index, "row": index + 1,
                      "previous_timestamp_utc": str(rows[index].get("timestamp_utc")),
                      "timestamp_utc": str(rows[index + 1].get("timestamp_utc")),
                      "step_s": (rows[index + 1]["_timestamp"] - rows[index]["_timestamp"]).total_seconds()}
                     for index in range(len(rows) - 1)
                     if rows[index]["_timestamp"] is not None and rows[index + 1]["_timestamp"] is not None and
                     rows[index + 1]["_timestamp"] < rows[index]["_timestamp"]]
    gaps = [b - a for a, b in zip(telemetry_times, telemetry_times[1:]) if a is not None and b is not None]
    check("telemetry_monotonic_and_sample_gaps", times_increasing and (not gaps or max(gaps) <= max_gap),
          {"strictly_increasing": bool(times_increasing), "ordering_basis": "MONOTONIC_ELAPSED_S",
           "max_gap_s": max(gaps) if gaps else None, "limit_s": max_gap,
           "utc_strictly_increasing": times_valid and all(step > 0 for step in utc_steps),
           "utc_backward_step_count": len(utc_backwards),
           "utc_maximum_backward_step_s": max((-item["step_s"] for item in utc_backwards), default=0.0),
           "utc_backward_steps": utc_backwards,
           "utc_policy": "Original UTC values retained; wall-clock ordering is diagnostic. Valid UTC and bounded UTC/elapsed drift are independently required."})
    if times_valid:
        anchor = utc_times[0]
        elapsed_anchor = telemetry_times[0]
        drift = max(abs((utc - anchor).total_seconds() - (elapsed - elapsed_anchor)) for utc, elapsed in zip(utc_times, telemetry_times))
    else:
        drift = None
    check("telemetry_timestamp_consistency", drift is not None and drift <= 2.0, {"maximum_UTC_elapsed_drift_s": drift, "limit_s": 2.0})
    event_times = [item["elapsed_s"] for item in events]
    events_valid = bool(events) and all(value is not None and value >= 0 for value in event_times) and all(item["_timestamp"] is not None and not item["payload"].get("_invalid_payload") for item in events)
    ordered_events = events_valid and all(b >= a for a, b in zip(event_times, event_times[1:]))
    check("event_log_valid_and_ordered", ordered_events, {"count": len(events), "monotonic_nondecreasing": bool(ordered_events)})
    critical_rows = [row for row in rows if fresh(row, age)]
    check("fresh_complete_telemetry", len(critical_rows) >= min_samples, {"fresh_sample_count": len(critical_rows), "minimum": min_samples, "maximum_stream_age_s": age})
    plausible = bool(critical_rows) and all(-90 <= row["latitude_deg"] <= 90 and -180 <= row["longitude_deg"] <= 180 and
                0 <= row["battery_remaining_fraction"] <= 1 and abs(row["relative_altitude_m"] + row["down_m"]) <= max(3.0, z_tol * 2)
                for row in critical_rows)
    check("telemetry_numeric_ranges_and_NED_height", plausible, "Finite global/local position, velocity and battery; home-relative NED down agrees with relative altitude within 3m or twice configured altitude tolerance.")
    ready_rows = [row for row in rows if fresh(row, age, include_health=True) and row["connection_state"] is True and
                  all(row[key] is True for key in ("health_global_position_ok", "health_local_position_ok", "health_home_position_ok"))]
    ready_time = first_event("HEALTH_READY")
    arm_command_time = first_event("ARM_COMMAND_SUCCEEDED")
    connected_time = first_event("MAVSDK_CONNECTED")
    ready_before_arm = (ready_time is not None and arm_command_time is not None and connected_time is not None and connected_time <= ready_time <= arm_command_time and
                        any(row["elapsed_s"] <= arm_command_time + sample_interval * 2 and row["elapsed_s"] >= max(0, ready_time - max_gap) for row in ready_rows))
    check("MAVSDK_connection_and_health_ready", ready_before_arm, {"connected_event_s": connected_time, "health_ready_event_s": ready_time, "arm_command_s": arm_command_time, "fresh_healthy_samples": len(ready_rows)})
    armed_rows = [row for row in critical_rows if row["armed"] is True and row["connection_state"] is True]
    arm_time = next((row["elapsed_s"] for row in armed_rows if arm_command_time is not None and row["elapsed_s"] >= arm_command_time - sample_interval * 2), None)
    check("arm_observed_after_MAVSDK_command", arm_time is not None and event_exists("ARM_COMMAND_SUCCEEDED"), {"first_armed_telemetry_s": arm_time})
    takeoff_command = first_event("TAKEOFF_COMMAND_SUCCEEDED")
    airborne_rows = [row for row in critical_rows if row["armed"] is True and row["in_air"] is True and row["connection_state"] is True]
    takeoff_rows = [row for row in airborne_rows if row["relative_altitude_m"] >= takeoff_min and takeoff_command is not None and row["elapsed_s"] >= takeoff_command]
    takeoff_time = takeoff_rows[0]["elapsed_s"] if takeoff_rows else None
    initial_ground = any(row["armed"] is False and row["in_air"] is False and arm_command_time is not None and row["elapsed_s"] <= arm_command_time + sample_interval * 2 for row in critical_rows)
    check("takeoff_observed_from_ground", initial_ground and takeoff_time is not None and takeoff_command is not None and arm_time is not None and arm_command_time <= takeoff_command,
          {"initial_ground_observed": initial_ground, "MAVSDK_takeoff_command_s": takeoff_command, "altitude_threshold_m": takeoff_min, "first_above_threshold_s": takeoff_time,
           "maximum_observed_relative_altitude_m": max((row["relative_altitude_m"] for row in critical_rows), default=None)})
    hover = _longest_interval(rows, lambda row: fresh(row, age) and row["armed"] is True and row["in_air"] is True and row["connection_state"] is True and
                             takeoff_time is not None and row["elapsed_s"] >= takeoff_time and abs(row["relative_altitude_m"] - target_alt) <= z_tol and
                             math.hypot(row["vnorth_m_s"], row["veast_m_s"]) <= 1.0 and abs(row["vdown_m_s"]) <= 1.0, max_gap)
    if scenario == "smoke":
        hover_required = float(cfg.get("smoke_hover_s", verification.get("hover_s", 4.0)))
        check("hover_observed", hover["duration_s"] >= hover_required - dwell_slack, {**hover, "required_s": hover_required, "sampling_slack_s": dwell_slack})

    waypoint_results = []
    previous_waypoint_end = takeoff_time
    if scenario == "inspection":
        waypoints = cfg.get("waypoints", [])
        check("three_waypoints_configured", isinstance(waypoints, list) and len(waypoints) == 3, {"count": len(waypoints) if isinstance(waypoints, list) else None})
        for index, waypoint in enumerate(waypoints if isinstance(waypoints, list) else []):
            wp_id = str(waypoint.get("id", f"WP{index + 1}"))
            north, east, altitude = (float(waypoint[key]) for key in ("north_m", "east_m", "altitude_m"))
            hold_s = float(waypoint.get("hold_s", cfg.get("hold_s", 4.0)))
            qualifying = lambda row: fresh(row, age) and row["armed"] is True and row["in_air"] is True and row["connection_state"] is True and previous_waypoint_end is not None and row["elapsed_s"] >= previous_waypoint_end and math.hypot(row["north_m"] - north, row["east_m"] - east) <= xy_tol and abs(row["relative_altitude_m"] - altitude) <= z_tol
            dwell = _longest_interval(rows, qualifying, max_gap)
            reached = [item for item in event_by_name.get("WAYPOINT_REACHED", []) if str(item["payload"].get("waypoint_id", item["payload"].get("id", ""))) == wp_id]
            holds = [item for item in event_by_name.get("HOLD_COMPLETED", []) if str(item["payload"].get("waypoint_id", item["payload"].get("id", ""))) == wp_id]
            reached_event = next((item["elapsed_s"] for item in reached if item["elapsed_s"] is not None and previous_waypoint_end is not None and item["elapsed_s"] >= previous_waypoint_end - sample_interval * 2), None)
            hold_event = next((item["elapsed_s"] for item in holds if item["elapsed_s"] is not None and reached_event is not None and item["elapsed_s"] >= reached_event + hold_s - dwell_slack), None)
            timing_matches = dwell["start_s"] is not None and reached_event is not None and hold_event is not None and reached_event <= dwell["end_s"] + max_gap and hold_event >= dwell["start_s"] - max_gap and hold_event <= dwell["end_s"] + max_gap
            passed = dwell["duration_s"] >= hold_s - dwell_slack and timing_matches
            result = {"waypoint_id": wp_id, "target_home_relative_ned": [north, east, -altitude], "xy_tolerance_m": xy_tol,
                      "altitude_tolerance_m": z_tol, "hold_required_s": hold_s, "sampling_slack_s": dwell_slack,
                      "reached_event_s": reached_event, "hold_completed_event_s": hold_event, **dwell, "passed": passed}
            waypoint_results.append(result)
            check(f"waypoint_{wp_id}_reached_and_held", passed, result)
            previous_waypoint_end = dwell["end_s"] if passed else None

    rtl_command_time = first_event("RTL_COMMAND_SUCCEEDED")
    if rtl_command_time is None:
        rtl_command_time = first_event("SAFETY_RTL_COMMAND_SUCCEEDED")
    rtl_rows = [row for row in airborne_rows if row["flight_mode"] == "RETURN_TO_LAUNCH" and rtl_command_time is not None and row["elapsed_s"] >= rtl_command_time - sample_interval * 2]
    rtl_start = rtl_rows[0]["elapsed_s"] if rtl_rows else None
    return_rows = [row for row in critical_rows if rtl_start is not None and row["elapsed_s"] >= rtl_start and
                   math.hypot(row["north_m"], row["east_m"]) <= home_tol and row["relative_altitude_m"] <= max(target_alt + z_tol, 5.0)]
    return_time = return_rows[0]["elapsed_s"] if return_rows else None
    if scenario != "smoke":
        after_mission = previous_waypoint_end if scenario == "inspection" else takeoff_time
        check("RTL_MAVSDK_command_and_PX4_mode_observed", rtl_command_time is not None and rtl_start is not None and after_mission is not None and rtl_command_time >= after_mission - max_gap,
              {"MAVSDK_RTL_command_s": rtl_command_time, "first_RETURN_TO_LAUNCH_telemetry_s": rtl_start, "RTL_samples": len(rtl_rows)})
        check("return_near_home_observed", return_time is not None, {"first_near_home_after_RTL_s": return_time, "home_xy_tolerance_m": home_tol})
    else:
        check("smoke_land_MAVSDK_command", event_exists("LAND_COMMAND_SUCCEEDED", after=takeoff_time), {"MAVSDK_land_command_s": first_event("LAND_COMMAND_SUCCEEDED")})

    ground_rows = [row for row in critical_rows if takeoff_time is not None and row["elapsed_s"] > takeoff_time and row["in_air"] is False and
                   abs(row["relative_altitude_m"]) <= landed_max and row["connection_state"] is True and
                   (scenario == "smoke" or (rtl_start is not None and row["elapsed_s"] > rtl_start))]
    landed_time = ground_rows[0]["elapsed_s"] if ground_rows else None
    final_row = critical_rows[-1] if critical_rows else None
    disarmed_rows = [row for row in ground_rows if row["armed"] is False]
    disarm_time = disarmed_rows[0]["elapsed_s"] if disarmed_rows else None
    check("landed_after_airborne_flight", landed_time is not None and bool(airborne_rows), {"landed_telemetry_s": landed_time, "landed_altitude_max_m": landed_max, "airborne_sample_count": len(airborne_rows)})
    final_disarmed = final_row is not None and final_row["armed"] is False and final_row["in_air"] is False and abs(final_row["relative_altitude_m"]) <= landed_max and disarm_time is not None
    check("final_disarmed_on_ground", final_disarmed and event_exists("DISARM_OBSERVED", after=landed_time - max_gap if landed_time is not None else None),
          {"first_disarmed_after_landing_s": disarm_time, "final_elapsed_s": final_row["elapsed_s"] if final_row else None,
           "final_armed": final_row["armed"] if final_row else None, "final_in_air": final_row["in_air"] if final_row else None,
           "disarm_observed_event_s": first_event("DISARM_OBSERVED")})
    if rows and final_row is not None:
        final_age = rows[-1]["elapsed_s"] - final_row["elapsed_s"] if rows[-1]["elapsed_s"] is not None else None
        check("final_state_has_fresh_telemetry", final_age is not None and final_age <= age, {"fresh_final_sample_distance_to_log_end_s": final_age, "maximum_s": age})
    else:
        check("final_state_has_fresh_telemetry", False, "No complete fresh final telemetry")

    safety_results = None
    if scenario in {"ai_failure", "low_energy"}:
        safety_results = verify_safety(events, scenario, run_dir, cfg, rtl_command_time, rtl_start)
        for item in safety_results["checks"]:
            checks.append(item)
    errors = [item for item in events if item["event"] in {"RUN_FAILED", "UNHANDLED_EXCEPTION", "COMMAND_FAILED", "MISSION_TIMEOUT", "CONNECTION_LOST", "SAFETY_RTL_COMMAND_BLOCKED", "SAFETY_PX4_RTL_NOT_OBSERVED"} or item["event"].endswith("_COMMAND_FAILED")]
    check("no_recorded_fatal_failure", not errors, {"fatal_events": [{"event": item["event"], "elapsed_s": item["elapsed_s"], "payload": item["payload"]} for item in errors]})
    result = {
        "schema": "phase5-px4-run-verification-1.0", "run_id": metadata.get("run_id", run_dir.name),
        "scenario": scenario, "verified_utc": datetime.now(timezone.utc).isoformat(),
        "status": "PASS" if checks and all(item["passed"] for item in checks) else "FAIL",
        "pass_requires": "Fresh chronological motion/battery/health subscription receipts, explicitly labelled SDK cached-state getter read ages, observed state transitions and corresponding successful MAVSDK command events; process exit is not used.",
        "telemetry_freshness_sources": age_sources,
        "state_freshness_limit": "Getter observation age is not PX4/MAVLink packet age; separate state callback receipt ages are retained by the logger.",
        "mission_source": "PX4_SITL", "execution_evidence_status": "REAL PX4 SITL SOFTWARE RESULT" if checks and all(item["passed"] for item in checks) else "PX4 SITL RUN NOT ACCEPTED",
        "ai_source": "INDEPENDENT_PUBLIC_SAMPLE", "integration_scope": "WORKFLOW_LEVEL_INTEGRATION; no live camera/flight sensor synchronization",
        "safety_input_status": "SIMULATED SAFETY INPUT" if scenario in {"ai_failure", "low_energy"} else "NOT APPLICABLE",
        "configuration_sha256": cfg_hash, "evidence_files": {"telemetry": {"path": telemetry_path.name, "sha256": sha256(telemetry_path)},
            "events": {"path": events_path.name, "sha256": sha256(events_path)},
            "metadata": {"path": metadata_path.name, "sha256": sha256(metadata_path)} if metadata_path else None,
            "telemetry_provenance": {"path": provenance_path.name, "sha256": sha256(provenance_path)} if provenance_path.is_file() else None},
        "sample_count": len(rows), "fresh_sample_count": len(critical_rows), "event_count": len(events),
        "duration_s": telemetry_times[-1] - telemetry_times[0] if times_valid else None,
        "waypoints": waypoint_results, "safety": safety_results,
        "check_count": len(checks), "passed_count": sum(item["passed"] for item in checks), "checks": checks,
        "unverified": ["REAL AIRCRAFT FLIGHT", "PHYSICAL ENDURANCE", "PHYSICAL THRUST", "STRUCTURAL STRENGTH", "PROJECT AIRFRAME DYNAMICS", "LIVE GAZEBO CAMERA AI"],
    }
    return result


def verify_safety(events: list[dict[str, Any]], scenario: str, run_dir: Path, cfg: dict[str, Any], rtl_command_s: float | None, rtl_mode_s: float | None) -> dict[str, Any]:
    """Replay the unchanged approved policy on the recorded synthetic input."""
    checks = []

    def add(name, passed, detail):
        checks.append({"check": name, "passed": bool(passed), "detail": detail})

    records = []
    for event in events:
        if event["event"] in {"SAFETY_ADAPTER_RESULT", "SAFETY_STATE_RESULT", "SAFETY_STEP"}:
            payload = event["payload"]
            trace = payload.get("policy_trace")
            candidates = trace if isinstance(trace, list) else [payload.get("record", payload)]
            for record in candidates:
                if isinstance(record, dict) and {"observation", "safety_output", "adapter_output"} <= record.keys():
                    records.append((event, record, payload))
    add("safety_original_adapter_records_present", bool(records), {"record_count": len(records)})
    replay_results = []
    replay_error = None
    try:
        if str(PROJECT_ROOT) not in sys.path:
            sys.path.insert(0, str(PROJECT_ROOT))
        from simulation.mission_command_adapter import MissionCommandAdapter
        design_path = cfg.get("safety_design_config")
        if design_path:
            design_path = Path(design_path)
            if not design_path.is_absolute():
                design_path = PROJECT_ROOT / design_path
        else:
            design_path = PROJECT_ROOT / "configs" / "design_config.yaml"
        adapter = MissionCommandAdapter(design_path, run_id="independent-verifier-replay")
        for event, record, payload in records:
            replay = adapter.step(record["observation"])
            same = record.get("configuration_sha256") == adapter.configuration_sha256 and all(
                replay["safety_output"].get(key) == record["safety_output"].get(key)
                for key in ("state", "request_action", "task_action", "accepted_input")) and all(
                replay["adapter_output"].get(key) == record["adapter_output"].get(key)
                for key in ("mission_command", "flight_command", "mapping_accepted"))
            replay_results.append({"event_s": event["elapsed_s"], "state": record["safety_output"].get("state"),
                "request": record["safety_output"].get("request_action"), "flight_command": record["adapter_output"].get("flight_command"), "matches_unchanged_policy": same})
    except Exception as exc:
        replay_error = type(exc).__name__
    add("safety_replay_matches_unchanged_policy", bool(records) and replay_error is None and len(replay_results) == len(records) and all(item["matches_unchanged_policy"] for item in replay_results),
        {"replay": replay_results, "error": replay_error})
    simulated_label = any(payload.get("input_evidence_status", payload.get("safety_input_status")) == "SIMULATED SAFETY INPUT" for _, _, payload in records)
    add("synthetic_stimulus_distinguished_from_real_PX4", simulated_label, "Safety input must be explicitly SIMULATED SAFETY INPUT; PX4 telemetry is the separate execution evidence.")
    source_paths = (PROJECT_ROOT / "safety" / "state_machine.py", PROJECT_ROOT / "simulation" / "mission_command_adapter.py")
    actual_sources = {path.relative_to(PROJECT_ROOT).as_posix(): sha256(path) for path in source_paths}
    original_sources_match = bool(records) and all(isinstance(payload.get("original_source_sha256"), dict) and
        {key.replace("\\", "/"): value for key, value in payload["original_source_sha256"].items()} == actual_sources for _, _, payload in records)
    add("original_safety_source_fingerprints_match", original_sources_match, {"actual_sha256": actual_sources})
    gate_allowed = bool(records) and all(payload.get("safe_return_request_accepted") is True and payload.get("precommand_telemetry_gate", {}).get("allowed") is True for _, _, payload in records)
    add("safety_return_request_passes_precommand_gate", gate_allowed, "The original return mapping and fresh connected airborne PX4 capability gate must both permit the command.")
    mapped_return = [(event, record) for event, record, _ in records if record["safety_output"].get("accepted_input") is True and
                     record["adapter_output"].get("mapping_accepted") is True and record["adapter_output"].get("flight_command") == "RETURN_HOME" and
                     record["safety_output"].get("request_action") in {"RETURN_HOME_REQUEST", "RETURN_AFTER_ABORT_REQUEST"}]
    if scenario == "ai_failure":
        perception = [(event, record) for event, record, _ in records if record["observation"].get("ai_module_ok") is False and record["safety_output"].get("state") == "PERCEPTION_UNAVAILABLE"]
        abort = [(event, record) for event, record in mapped_return if record["observation"].get("operator_command") == "REQUEST_MISSION_ABORT" and record["safety_output"].get("state") == "MISSION_ABORT"]
        chain = bool(perception and abort) and perception[0][0]["elapsed_s"] is not None and abort[0][0]["elapsed_s"] is not None and perception[0][0]["elapsed_s"] <= abort[0][0]["elapsed_s"]
        add("AI_failure_preserves_policy_then_explicit_abort", chain, {"perception_records": len(perception), "approved_abort_records": len(abort),
            "meaning": "AI failure itself stops intelligent inspection; the documented inspection-required mission policy requests abort through the existing operator-command input."})
        return_records = abort
    else:
        returning = [(event, record) for event, record in mapped_return if record["safety_output"].get("state") == "RETURN_HOME" and
                     number(record["observation"].get("battery_soc_fraction")) is not None and number(record["observation"].get("battery_soc_fraction")) <= 0.08]
        add("low_energy_threshold_request_observed", bool(returning), {"approved_return_records": len(returning), "note": "SOC/reserve inputs are simulated; hardware battery response is not verified."})
        return_records = returning
    safety_command = [event for event in events if event["event"] == "SAFETY_RTL_COMMAND_SUCCEEDED"]
    acknowledged = any(event["payload"].get("mavsdk_command_acknowledged") is True and event["payload"].get("command") == "MAVSDK.action.return_to_launch" for event in safety_command)
    add("safety_MAVSDK_RTL_acknowledged", acknowledged, {"acknowledged_events": sum(event["payload"].get("mavsdk_command_acknowledged") is True for event in safety_command)})
    causal = (bool(return_records and safety_command) and acknowledged and rtl_command_s is not None and rtl_mode_s is not None and
              return_records[-1][0]["elapsed_s"] is not None and return_records[-1][0]["elapsed_s"] <= rtl_command_s <= rtl_mode_s + 1.0)
    add("SafetyState_to_MAVSDK_to_PX4_RTL_causal_order", causal,
        {"mapped_return_event_s": return_records[-1][0]["elapsed_s"] if return_records else None,
         "successful_safety_MAVSDK_RTL_events": len(safety_command), "RTL_command_s": rtl_command_s, "PX4_RETURN_TO_LAUNCH_s": rtl_mode_s})
    return {"input_status": "SIMULATED SAFETY INPUT", "PX4_execution_status": "REAL PX4 SITL SOFTWARE RESULT" if causal else "NOT VERIFIED",
            "scenario": scenario, "checks": checks}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path, help="JSON-compatible YAML mission config")
    parser.add_argument("--scenario", choices=sorted(SCENARIOS))
    parser.add_argument("--output", type=Path, help="Default: run-dir/verification.json")
    args = parser.parse_args(argv)
    try:
        result = verify_run(args.run_dir, args.config, args.scenario)
    except Exception as exc:
        result = {"schema": "phase5-px4-run-verification-1.0", "status": "FAIL", "scenario": args.scenario,
                  "verified_utc": datetime.now(timezone.utc).isoformat(), "error_type": type(exc).__name__,
                  "pass_requires": "Actual evidence is required; missing or unreadable files cannot PASS."}
    output = args.output or args.run_dir / "verification.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": result["status"], "scenario": result.get("scenario"), "output_file": output.name,
                      "passed": result.get("passed_count", 0), "checks": result.get("check_count", 0)}, ensure_ascii=False))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
