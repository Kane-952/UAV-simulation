"""Second pass over raw CSVs, independent of the competition verifier and its verdicts."""
import json
import math
from collections import Counter

from .common import MISSION, ROOT, read_csv, read_json, require
from .inspection import check_completion


def ordered_times(rows):
    times = [float(row["elapsed_s"]) for row in rows]
    require(times and all(math.isfinite(t) for t in times)
            and all(a < b for a, b in zip(times, times[1:])), "Invalid elapsed time")
    return times


def check_trace(flight, scenario, telemetry, events, cfg):
    """Rebuild a mission trace. Event order and telemetry are checked separately."""
    times = ordered_times(telemetry)
    ordered_times(events)
    require(all(row["run_id"] == flight and row["scenario"] == scenario
                and row["mission_source"] == "PX4_SITL" for row in telemetry), "Mixed runs")
    require(max(b - a for a, b in zip(times, times[1:])) <= cfg["verification"]["max_sample_gap_s"],
            "Telemetry gap")
    normal = scenario == "inspection"
    waypoints = cfg["waypoints"] if normal else cfg["waypoints"][:1]
    prefix = "" if normal else "SAFETY_"
    expected = ["TAKEOFF_COMMAND_SUCCEEDED"]
    for _ in waypoints:
        expected += ["WAYPOINT_REACHED", "HOLD_COMPLETED"]
        if normal:
            expected += ["INSPECTION_TRIGGER", "AI_INSPECTION_COMPLETED"]
    if not normal:
        expected += ["SAFETY_INPUT_INJECTED", "SAFETY_ADAPTER_RESULT"]
    expected += [prefix + "RTL_COMMAND_REQUESTED", prefix + "RTL_COMMAND_SUCCEEDED",
                 prefix + "PX4_RTL_OBSERVED", "RETURN_HOME_OBSERVED", "LAND_COMMAND_REQUESTED",
                 "LAND_OBSERVED", "DISARM_OBSERVED"]
    relevant = set(expected) | {"RUN_FAILED", "SAFETY_INPUT_INJECTED", "SAFETY_ADAPTER_RESULT",
                                "INSPECTION_TRIGGER", "AI_INSPECTION_COMPLETED"}
    milestones = [row for row in events if row["event"] in relevant
                  or row["event"].endswith(("RTL_COMMAND_REQUESTED", "RTL_COMMAND_SUCCEEDED",
                                             "PX4_RTL_OBSERVED"))]
    require([e["event"] for e in milestones] == expected, "Unexpected mission sequence")
    details = [(float(e["elapsed_s"]), json.loads(e["payload_json"])) for e in milestones]
    by_name = {e["event"]: entry for e, entry in zip(milestones, details, strict=True)}
    holds = []
    candidates = 0
    for i, wp in enumerate(waypoints):
        pos = 1 + i * (4 if normal else 2)
        (start, arrival), (stop, hold) = details[pos:pos + 2]
        require(arrival["waypoint_id"] == hold["waypoint_id"] == wp["id"], "Waypoint order")
        segment = [(t, sample) for t, sample in zip(times, telemetry) if start <= t <= stop]
        require(segment and segment[-1][0] - segment[0][0] >= wp["hold_s"], "Short hold")
        for _, row in segment:
            xy = math.hypot(float(row["north_m"]) - wp["north_m"],
                            float(row["east_m"]) - wp["east_m"])
            dz = abs(float(row["relative_altitude_m"]) - wp["altitude_m"])
            require(row["in_air"] == row["armed"] == "True" and xy <= cfg["waypoint_tolerance_m"]
                    and dz <= cfg["altitude_tolerance_m"], "Outside waypoint tolerance")
        holds.append(segment[-1][0] - segment[0][0])
        if normal:
            candidates += check_completion(flight, wp, details[pos+2][1], details[pos+3][1])
    injected = None
    if not normal:
        injected, payload = by_name["SAFETY_INPUT_INJECTED"]
        expected_input = {"ai_failure": "AI_MODULE_FAILURE", "low_energy": "LOW_ENERGY"}[scenario]
        require(payload["scenario"] == expected_input
                and payload["input_status"] == "SIMULATED SAFETY INPUT", "Fault label mismatch")
    request = by_name[prefix + "RTL_COMMAND_REQUESTED"][0]
    observed = by_name[prefix + "PX4_RTL_OBSERVED"][0]
    rtl = [t for t, row in zip(times, telemetry)
           if row["flight_mode"] == "RETURN_TO_LAUNCH" and row["in_air"] == "True"]
    require(rtl and request < rtl[0] < by_name["LAND_COMMAND_REQUESTED"][0],
            "No airborne return mode after request")
    last = telemetry[-1]
    distance = math.hypot(float(last["north_m"]), float(last["east_m"]))
    require(last["armed"] == last["in_air"] == "False" and distance <= cfg["home_tolerance_m"]
            and abs(float(last["relative_altitude_m"])) <= cfg["landed_altitude_max_m"],
            "Final state outside acceptance limits")
    return dict(run_id=flight, scenario=scenario, holds=len(holds), min_sampled_hold_s=round(min(holds), 3),
                ai_completions=len(waypoints) if normal else 0, candidates=candidates,
                fault_s=round(injected, 3) if injected is not None else "",
                rtl_request_s=round(request, 3), first_rtl_sample_s=round(rtl[0], 3),
                rtl_event_s=round(observed, 3), landed_s=round(by_name["LAND_OBSERVED"][0], 3),
                disarmed_s=round(by_name["DISARM_OBSERVED"][0], 3),
                final_distance_m=round(distance, 3), samples=len(times), events=len(events))


def crosscheck():
    cfg = read_json(MISSION)
    results = []
    for folder in sorted((ROOT / "evidence/runs").glob("run_*")):
        scenario = read_json(folder / "run_metadata.json")["scenario"]
        results.append(check_trace(folder.name, scenario, read_csv(folder / "telemetry.csv"),
                                   read_csv(folder / "events.csv"), cfg))
    require(Counter(row["scenario"] for row in results) ==
            {"inspection": 3, "ai_failure": 1, "low_energy": 1}, "Scenario coverage")
    for key, count in {"holds": 11, "ai_completions": 9, "candidates": 9,
                       "samples": 2354, "events": 3553}.items():
        require(sum(row[key] for row in results) == count, key)
    return results


if __name__ == "__main__":
    print(json.dumps(crosscheck(), indent=2))
