#!/usr/bin/env python3
"""Map the approved SafetyMachine requests to local simulated mission commands.

There is no PX4, MAVLink, actuator, network, or aircraft interface here. The
adapter neither runs a flight simulator nor synchronizes inspection imagery.
It preserves the original policy and independently checks capability guards
before exposing a simulated return/hold/land request to a demo consumer.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from safety.state_machine import SafetyMachine, load_safety_config

DEFAULT_CONFIG = ROOT / "configs" / "design_config.yaml"
EVIDENCE_STATUS = "SIMULATED CONTROL REQUEST"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _positive_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value > 0


def _true(observation, *keys):
    return all(observation.get(key) is True for key in keys)


def capability_guards(observation, policy):
    """Defensive gates, using the approved configuration's synthetic reserve."""
    basic = _true(observation, "fc_healthy", "basic_control_available")
    hold = basic and _true(observation, "local_position_valid", "height_estimate_valid")
    reserve_entry = policy.get("minimum_energy_reserve_Wh", {})
    configured_reserve = reserve_entry.get("value")
    observed_reserve = observation.get("reserve_energy_Wh")
    remaining = observation.get("remaining_energy_Wh")
    return_need = observation.get("return_energy_required_Wh")
    land_need = observation.get("landing_energy_required_Wh")
    valid_reserves = _positive_number(configured_reserve) and isinstance(observed_reserve, (int, float)) and not isinstance(observed_reserve, bool) and math.isfinite(observed_reserve) and observed_reserve >= 0
    valid_remaining = isinstance(remaining, (int, float)) and not isinstance(remaining, bool) and math.isfinite(remaining) and remaining >= 0
    reserve = max(configured_reserve, observed_reserve) if valid_reserves else None
    return_energy = bool(valid_remaining and valid_reserves and _positive_number(return_need) and remaining >= return_need + reserve)
    land_energy = bool(valid_remaining and _positive_number(land_need) and remaining >= land_need)
    return_position = _true(observation, "global_position_valid", "height_estimate_valid", "home_valid", "return_path_safe")
    return {
        "basic_control_available": basic,
        "return_position_path_valid": return_position,
        "return_energy_sufficient": return_energy,
        "return_allowed": basic and return_position and return_energy,
        "hold_allowed": hold,
        "land_allowed": hold and land_energy,
        "manual_request_allowed": basic and _true(observation, "pilot_link_available"),
        "reserve_gate_Wh": reserve,
        "parameter_status": "DESIGN ONLY",
        "parameter_source": reserve_entry.get("source", "MISSING"),
        "parameter_assumption": reserve_entry.get("assumption", "MISSING"),
    }


def map_safety_request(safety_output, observation, policy, run_id="local-simulated-adapter"):
    """Pure mapping; inputs must be the result and observation of the same step.

    Consumers should prefer MissionCommandAdapter.step(), which calls the real
    approved state machine. No command returned here has been sent anywhere.
    """
    if not isinstance(safety_output, dict) or not isinstance(observation, dict):
        raise ValueError("Safety output and observation must be dictionaries")
    guards = capability_guards(observation, policy)
    request = safety_output.get("request_action", "UNKNOWN")
    state = safety_output.get("state", "UNKNOWN")
    accepted = safety_output.get("accepted_input") is True
    task_action = safety_output.get("task_action", "DO_NOT_START")
    result = {
        "run_id": run_id,
        "state": state,
        "original_request": request,
        "original_task_action": task_action,
        "mission_command": "HOLD_MISSION",
        "flight_command": "NONE",
        "inspection_command": task_action,
        "mapping_accepted": False,
        "mapping_reason": "Unknown request; no new simulated flight command permitted",
        "capability_guards": guards,
        "evidence_status": EVIDENCE_STATUS,
        "software_execution_status": "REAL SOFTWARE RESULT",
        "command_executed": False,
        "flight_action_executed": False,
        "px4_connected": False,
        "actuator_interface": "NONE",
        "ai_flight_stream_synchronized": False,
        "limitation": "Local simulated requests only; no PX4, flight simulator, aircraft, actuator, or synchronized image stream is controlled.",
    }

    def mapped(mission, flight, reason):
        result.update(mission_command=mission, flight_command=flight, mapping_accepted=True, mapping_reason=reason)

    # Rejected observations must not replay the previous state's flight action.
    if not accepted:
        result.update(mission_command="REJECT_INPUT", inspection_command="PAUSE_UNTRUSTED_INPUT", mapping_reason="Original SafetyMachine rejected this observation; no new flight action")
    elif request in {"RECOVERY_PENDING_OPERATOR_ACK", "RECOVERY_REQUIRES_GROUND_INSPECTION"}:
        mapped("HOLD_MISSION", "NONE", "Recovery/ground inspection acknowledgement is pending; no old return or land request is replayed")
    elif request in {"BLOCK_TAKEOFF", "BLOCK_TAKEOFF_NO_VALID_INPUT"}:
        mapped("BLOCK_TAKEOFF", "NONE", "Takeoff remains blocked by approved safety preconditions")
    elif request in {"RETURN_HOME_REQUEST", "RETURN_AFTER_ABORT_REQUEST"}:
        expected_state = "RETURN_HOME" if request == "RETURN_HOME_REQUEST" else "MISSION_ABORT"
        if state == expected_state and guards["return_allowed"]:
            mission = "RETURN_HOME" if state == "RETURN_HOME" else "MISSION_ABORT"
            mapped(mission, "RETURN_HOME", "Approved request and current control/position/path/energy guards permit a simulated return request")
        else:
            result.update(mission_command="MISSION_ABORT", mapping_reason="Return request rejected by state/capability guard; no substitute autonomous action is invented")
    elif request == "LOCAL_HOLD_REQUEST":
        if state == "HOVER" and guards["hold_allowed"]:
            mapped("PAUSE_MISSION", "HOLD_POSITION", "Approved local-hold request with valid basic/local/height capabilities")
        else:
            result.update(mission_command="MISSION_ABORT", mapping_reason="Local hold rejected by state/capability guard")
    elif request == "CONTROLLED_LAND_REQUEST":
        if state == "EMERGENCY_LAND" and guards["land_allowed"]:
            mapped("MISSION_ABORT", "LAND", "Approved land request with basic/local/height and landing-energy guards; safe outcome is not proven")
        else:
            result.update(mission_command="MISSION_ABORT", mapping_reason="Land request rejected by state/capability guard")
    elif request in {"MANUAL_ALTITUDE_REQUEST", "MANUAL_STABILIZED_REQUEST", "MANUAL_CONTROL_REQUEST"}:
        if state == "MANUAL_CONTROL" and guards["manual_request_allowed"]:
            mapped("PAUSE_MISSION", "REQUEST_OPERATOR_CONTROL", "Only an operator-control request is recorded; autonomous manoeuvres are not inferred")
        else:
            result.update(mission_command="MISSION_ABORT", mapping_reason="Manual request rejected by state/capability guard")
    elif request == "KEEP_BASE_FLIGHT_CONTROL":
        if guards["basic_control_available"] and state in {"NORMAL", "PERCEPTION_UNAVAILABLE"}:
            mission = "CONTINUE_BASE_MISSION"
            mapped(mission, "KEEP_BASE_CONTROL", "Perception and base-control requests remain separate; no return or motor-stop request is generated")
        else:
            result.update(mission_command="MISSION_ABORT", mapping_reason="Base-control request rejected by state/capability guard")
    elif request == "WARN_OPERATOR_KEEP_BASE_CONTROL":
        if state == "WARNING" and guards["basic_control_available"]:
            mapped("CONTINUE_WITH_WARNING", "KEEP_BASE_CONTROL", "Warning SOC is not promoted to the return SOC threshold")
        else:
            result.update(mission_command="MISSION_ABORT", mapping_reason="Warning/base-control request rejected by state/capability guard")
    elif request in {"NO_SAFE_AUTONOMY_DEMONSTRATED", "NO_SAFE_MANUAL_CONTROL_DEMONSTRATED", "OPERATOR_RECOVERY_REVIEW_REQUIRED"}:
        mapped("MISSION_ABORT", "NONE", "No safe autonomous recovery is demonstrated; adapter records abort without flight action")
    return result


class MissionCommandAdapter:
    """Approved stateful policy followed by a conservative local request map."""
    def __init__(self, config_path=DEFAULT_CONFIG, run_id="local-simulated-adapter"):
        self.config_path = Path(config_path)
        self.configuration_sha256 = sha256(self.config_path)
        self.policy = load_safety_config(self.config_path)
        self.machine = SafetyMachine(self.policy)
        self.run_id = run_id
        self.history = []

    def step(self, observation):
        safety_output = self.machine.step(observation)
        # Invalid non-object input has already been recorded by SafetyMachine.
        mapping_input = observation if isinstance(observation, dict) else {}
        mapped = map_safety_request(safety_output, mapping_input, self.policy, self.run_id)
        record = {
            "run_id": self.run_id,
            "sequence_index": len(self.history),
            "configuration_sha256": self.configuration_sha256,
            "observation": copy.deepcopy(self.machine.history[-1]["input"]),
            "safety_output": copy.deepcopy(safety_output),
            "adapter_output": mapped,
        }
        self.history.append(copy.deepcopy(record))
        return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--input", type=Path, required=True, help="JSON list of synthetic observations, not a live device feed")
    parser.add_argument("--run-id", default="local-simulated-adapter-cli")
    args = parser.parse_args(argv)
    observations = json.loads(args.input.read_text(encoding="utf-8-sig"))
    if not isinstance(observations, list):
        parser.error("Input must be a list")
    adapter = MissionCommandAdapter(args.config, args.run_id)
    for observation in observations:
        adapter.step(observation)
    print(json.dumps({"run_id": args.run_id, "evidence_status": EVIDENCE_STATUS, "history": adapter.history}, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
