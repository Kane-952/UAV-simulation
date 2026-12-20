"""Stateful task-safety request simulator; no actuator or autopilot interface.

This program evaluates synthetic observations, remembers interrupted tasks,
requires operator acknowledgement for recovery, and records every event. It does
not implement PX4, control motors, certify a landing, or prove flight safety.
Numeric policy values are required from the single project design configuration.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "design_config.yaml"
STATES = frozenset({"NORMAL", "WARNING", "MISSION_ABORT", "RETURN_HOME", "HOVER", "EMERGENCY_LAND", "MANUAL_CONTROL", "PERCEPTION_UNAVAILABLE"})
COMMANDS = frozenset({"NONE", "ACKNOWLEDGE_RECOVERY", "REQUEST_MANUAL", "TAKEOFF_REQUEST", "REQUEST_MISSION_ABORT", "LANDED"})
POLICY_KEYS = ("warning_soc", "return_soc", "critical_soc", "communication_grace_s", "hover_grace_s", "mission_timeout_s", "minimum_energy_reserve_Wh")
BOOL_KEYS = ("airborne", "fc_healthy", "basic_control_available", "gnss_healthy", "global_position_valid", "local_position_valid", "height_estimate_valid", "home_valid", "return_path_safe", "pilot_link_available", "camera_ok", "ai_module_ok", "payload_latched")
NUMERIC_KEYS = ("timestamp_s", "battery_soc_fraction", "remaining_energy_Wh", "return_energy_required_Wh", "landing_energy_required_Wh", "reserve_energy_Wh", "mission_elapsed_s")
SOURCE_KEYS = ("source", "assumption", "status")


def finite_nonnegative(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite nonnegative number, excluding bool")
    return value


def safe_json_value(value):
    """Keep rejected input traceable without writing non-standard NaN JSON."""
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    if isinstance(value, dict):
        return {str(k): safe_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [safe_json_value(v) for v in value]
    return value


def load_safety_config(path=DEFAULT_CONFIG):
    obj = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    policy = obj["safety"]
    validate_policy(policy)
    return copy.deepcopy(policy)


def validate_policy(policy):
    expected_units = {"warning_soc": "fraction", "return_soc": "fraction", "critical_soc": "fraction", "communication_grace_s": "s", "hover_grace_s": "s", "mission_timeout_s": "s", "minimum_energy_reserve_Wh": "Wh"}
    for name in POLICY_KEYS:
        entry = policy[name]
        if not isinstance(entry, dict) or not all(isinstance(entry.get(k), str) and entry[k].strip() for k in (*SOURCE_KEYS, "unit")):
            raise ValueError(f"{name} requires value, unit, source, assumption and status")
        finite_nonnegative(entry["value"], name)
        if entry["unit"] != expected_units[name]:
            raise ValueError(f"{name} requires unit {expected_units[name]}; implicit unit conversion is forbidden")
    critical, returning, warning = (policy[k]["value"] for k in ("critical_soc", "return_soc", "warning_soc"))
    if not 0 < critical < returning < warning < 1:
        raise ValueError("Demo SOC thresholds must satisfy 0 < critical < return < warning < 1")
    for name in ("communication_grace_s", "hover_grace_s", "mission_timeout_s", "minimum_energy_reserve_Wh"):
        if policy[name]["value"] <= 0:
            raise ValueError(f"{name} must be positive")


class SafetyMachine:
    """Remembered state with guarded requests, latches, timers and event history."""

    def __init__(self, safety_config):
        validate_policy(safety_config)
        self.policy = copy.deepcopy(safety_config)
        self.state = "MISSION_ABORT"
        self.request_action = "BLOCK_TAKEOFF_NO_VALID_INPUT"
        self.task_action = "DO_NOT_START"
        self.history = []
        self.latched_faults = set()
        self._ground_reset_required = False
        self._last_timestamp = None
        self._comm_lost_since = None
        self._position_lost_since = None
        self._has_valid_observation = False

    def threshold(self, name):
        return self.policy[name]["value"]

    def _validate_observation(self, observation):
        if not isinstance(observation, dict):
            raise ValueError("Observation must be an object")
        required = set(BOOL_KEYS) | set(NUMERIC_KEYS) | set(SOURCE_KEYS) | {"operator_command"}
        missing = required - observation.keys()
        extra = observation.keys() - required
        if missing or extra:
            raise ValueError(f"Observation schema mismatch: missing={sorted(missing)}, unknown={sorted(extra)}")
        for key in BOOL_KEYS:
            if not isinstance(observation[key], bool):
                raise ValueError(f"{key} must be bool")
        for key in NUMERIC_KEYS:
            finite_nonnegative(observation[key], key)
        for key in ("return_energy_required_Wh", "landing_energy_required_Wh"):
            if observation[key] <= 0:
                raise ValueError(f"{key} must be positive; zero cannot stand for an unknown energy estimate")
        if observation["battery_soc_fraction"] > 1:
            raise ValueError("battery_soc_fraction must be in [0,1]")
        if self._last_timestamp is not None and observation["timestamp_s"] < self._last_timestamp:
            raise ValueError("Event timestamp must not go backwards")
        if observation["operator_command"] not in COMMANDS:
            raise ValueError("Unknown operator command")
        if observation["operator_command"] == "LANDED" and observation["airborne"]:
            raise ValueError("LANDED command contradicts airborne observation")
        for key in SOURCE_KEYS:
            if not isinstance(observation[key], str) or not observation[key].strip():
                raise ValueError(f"Observation requires {key}")

    @staticmethod
    def _basic(observation):
        return observation["fc_healthy"] and observation["basic_control_available"]

    @classmethod
    def _can_hold(cls, observation):
        return cls._basic(observation) and observation["local_position_valid"] and observation["height_estimate_valid"]

    def _can_return(self, observation):
        reserve = max(observation["reserve_energy_Wh"], self.threshold("minimum_energy_reserve_Wh"))
        energy_ok = observation["remaining_energy_Wh"] >= observation["return_energy_required_Wh"] + reserve
        return self._basic(observation) and observation["global_position_valid"] and observation["height_estimate_valid"] and observation["home_valid"] and observation["return_path_safe"] and energy_ok

    @classmethod
    def _can_land(cls, observation):
        # Emergency landing may consume the return reserve; no safe-outcome claim.
        return cls._can_hold(observation) and observation["remaining_energy_Wh"] >= observation["landing_energy_required_Wh"]

    @classmethod
    def _can_request_manual(cls, observation):
        return cls._basic(observation) and observation["pilot_link_available"]

    def _fallback(self, observation, allow_hold=False):
        if allow_hold and self._can_hold(observation):
            return "HOVER", "LOCAL_HOLD_REQUEST", "STOP_INSPECTION"
        if self._can_request_manual(observation):
            action = "MANUAL_ALTITUDE_REQUEST" if observation["height_estimate_valid"] else "MANUAL_STABILIZED_REQUEST"
            return "MANUAL_CONTROL", action, "STOP_INSPECTION"
        if self._can_land(observation):
            return "EMERGENCY_LAND", "CONTROLLED_LAND_REQUEST", "STOP_INSPECTION"
        return "MISSION_ABORT", "NO_SAFE_AUTONOMY_DEMONSTRATED", "STOP_INSPECTION"

    def _record(self, observation, previous, accepted, faults, reason):
        result = {
            "state": self.state, "previous_state": previous, "transitioned": previous != self.state,
            "accepted_input": accepted, "request_action": self.request_action, "task_action": self.task_action,
            "active_faults": sorted(faults), "latched_faults": sorted(self.latched_faults),
            "recovery_requires_operator_ack": bool(self.latched_faults),
            "ground_reset_required": self._ground_reset_required,
            "perception_available": accepted and observation["camera_ok"] and observation["ai_module_ok"],
            "reason": reason, "history_index": len(self.history),
            "evidence_status": "REAL SOFTWARE RESULT / SIMULATED SOFTWARE TEST",
            "actuator_interface": "NONE", "flight_action_executed": False,
            "limitation": "Action names are requests only; no flight, motor command or safe landing demonstrated.",
        }
        self.history.append({"input": safe_json_value(copy.deepcopy(observation)), "output": copy.deepcopy(result)})
        return result

    def step(self, observation):
        previous = self.state
        try:
            self._validate_observation(observation)
        except (KeyError, ValueError, TypeError) as exc:
            # Reject malformed updates without changing old state, clocks or latches.
            self.request_action = "NO_NEW_FLIGHT_ACTION_REJECTED_INPUT" if self._has_valid_observation else "BLOCK_TAKEOFF_NO_VALID_INPUT"
            self.task_action = "PAUSE_UNTRUSTED_INPUT" if self._has_valid_observation else "DO_NOT_START"
            return self._record(observation, previous, False, {"INVALID_INPUT"}, str(exc))

        now = observation["timestamp_s"]
        self._last_timestamp = now
        first_valid = not self._has_valid_observation
        self._has_valid_observation = True
        if not observation["pilot_link_available"]:
            if self._comm_lost_since is None:
                self._comm_lost_since = now
        else:
            self._comm_lost_since = None
        position_bad = not observation["global_position_valid"]
        if position_bad:
            if self._position_lost_since is None:
                self._position_lost_since = now
        else:
            self._position_lost_since = None

        faults = set()
        soc = observation["battery_soc_fraction"]
        if not self._basic(observation): faults.add("FLIGHT_CONTROLLER_FAILURE")
        if soc <= self.threshold("critical_soc"): faults.add("CRITICAL_BATTERY")
        elif soc <= self.threshold("return_soc"): faults.add("RETURN_BATTERY_LEVEL")
        elif soc <= self.threshold("warning_soc"): faults.add("LOW_BATTERY")
        reserve = max(observation["reserve_energy_Wh"], self.threshold("minimum_energy_reserve_Wh"))
        if observation["remaining_energy_Wh"] < observation["return_energy_required_Wh"] + reserve:
            faults.add("INSUFFICIENT_RETURN_ENERGY")
        if not observation["pilot_link_available"]: faults.add("COMMUNICATION_LOSS")
        if not observation["gnss_healthy"] or position_bad: faults.add("GNSS_POSITION_FAILURE")
        if not observation["camera_ok"]: faults.add("CAMERA_FAILURE")
        if not observation["ai_module_ok"]: faults.add("AI_MODULE_FAILURE")
        if not observation["payload_latched"]: faults.add("PAYLOAD_DETACHMENT")
        if observation["mission_elapsed_s"] >= self.threshold("mission_timeout_s"): faults.add("MISSION_TIMEOUT")
        if observation["operator_command"] == "REQUEST_MISSION_ABORT": faults.add("OPERATOR_MISSION_ABORT")

        # Restoration is explicit, and severe physical faults need a ground reset.
        if observation["operator_command"] == "ACKNOWLEDGE_RECOVERY" and not faults:
            if self._ground_reset_required and observation["airborne"]:
                self.request_action = "RECOVERY_REQUIRES_GROUND_INSPECTION"
                self.task_action = "STOP_INSPECTION"
                return self._record(observation, previous, True, faults, "Acknowledgement rejected: severe interruption requires landing and inspection")
            self.latched_faults.clear()
            self._ground_reset_required = False
            self.state, self.request_action, self.task_action = "NORMAL", "KEEP_BASE_FLIGHT_CONTROL", "INSPECTION_ALLOWED"
            return self._record(observation, previous, True, faults, "Healthy observations and explicit operator acknowledgement clear interruption")
        if not faults and self.latched_faults:
            self.request_action, self.task_action = "RECOVERY_PENDING_OPERATOR_ACK", "STOP_INSPECTION"
            return self._record(observation, previous, True, faults, "Observed recovery does not automatically restart the interrupted mission")

        previous_latches = set(self.latched_faults)
        self.latched_faults.update(faults)
        if "FLIGHT_CONTROLLER_FAILURE" in faults or "CRITICAL_BATTERY" in faults or ("PAYLOAD_DETACHMENT" in faults and observation["airborne"]):
            self._ground_reset_required = True

        reason = "No safety fault observed"
        if not observation["airborne"] and faults - {"CAMERA_FAILURE", "AI_MODULE_FAILURE"}:
            self.state, self.request_action, self.task_action = "MISSION_ABORT", "BLOCK_TAKEOFF", "DO_NOT_START"
            reason = "Ground safety preconditions failed; no launch request permitted"
        elif "FLIGHT_CONTROLLER_FAILURE" in faults:
            self.state, self.request_action, self.task_action = "MISSION_ABORT", "NO_SAFE_AUTONOMY_DEMONSTRATED", "STOP_INSPECTION"
            reason = "FC/basic control unavailable; requests cannot guarantee autonomous recovery"
        elif "CRITICAL_BATTERY" in faults or "INSUFFICIENT_RETURN_ENERGY" in faults:
            if self._can_land(observation):
                self.state, self.request_action, self.task_action = "EMERGENCY_LAND", "CONTROLLED_LAND_REQUEST", "STOP_INSPECTION"
            else:
                self.state, self.request_action, self.task_action = self._fallback(observation)
            reason = "Critical SOC or energy return gate failed; no unconditional return"
        elif "PAYLOAD_DETACHMENT" in faults or "RETURN_BATTERY_LEVEL" in faults:
            if self._can_return(observation):
                self.state, self.request_action, self.task_action = "RETURN_HOME", "RETURN_HOME_REQUEST", "STOP_INSPECTION"
            else:
                self.state, self.request_action, self.task_action = self._fallback(observation)
            reason = "Abort inspection and exit using valid control/position/energy conditions"
        elif position_bad:
            if self._can_request_manual(observation):
                self.state, self.request_action, self.task_action = self._fallback(observation)
            elif self._can_hold(observation) and now - self._position_lost_since < self.threshold("hover_grace_s"):
                self.state, self.request_action, self.task_action = "HOVER", "LOCAL_HOLD_REQUEST", "STOP_INSPECTION"
            else:
                self.state, self.request_action, self.task_action = self._fallback(observation)
            reason = "Global position invalid; return is forbidden; local hold is time-limited"
        elif "COMMUNICATION_LOSS" in faults:
            grace_elapsed = now - self._comm_lost_since >= self.threshold("communication_grace_s")
            if not grace_elapsed:
                self.state, self.request_action, self.task_action = self._fallback(observation, allow_hold=True)
            elif self._can_return(observation):
                self.state, self.request_action, self.task_action = "RETURN_HOME", "RETURN_HOME_REQUEST", "STOP_INSPECTION"
            else:
                self.state, self.request_action, self.task_action = self._fallback(observation)
            reason = "Remembered pilot-link loss; grace timer does not reset on repeated failed samples"
        elif "MISSION_TIMEOUT" in faults or "OPERATOR_MISSION_ABORT" in faults:
            self.state, self.task_action = "MISSION_ABORT", "STOP_INSPECTION"
            self.request_action = "RETURN_AFTER_ABORT_REQUEST" if self._can_return(observation) else "OPERATOR_RECOVERY_REVIEW_REQUIRED"
            reason = "Task deadline/operator abort stops inspection; any flight exit is a separately guarded request"
        elif observation["operator_command"] == "REQUEST_MANUAL":
            if self._can_request_manual(observation):
                self.state, self.request_action, self.task_action = "MANUAL_CONTROL", "MANUAL_CONTROL_REQUEST", "PAUSE_INSPECTION"
                self.latched_faults.add("OPERATOR_MANUAL_TAKEOVER")
            else:
                self.state, self.request_action, self.task_action = "MISSION_ABORT", "NO_SAFE_MANUAL_CONTROL_DEMONSTRATED", "STOP_INSPECTION"
            reason = "Operator request is permitted only with basic control and pilot link"
        elif "CAMERA_FAILURE" in faults or "AI_MODULE_FAILURE" in faults:
            self.state, self.request_action, self.task_action = "PERCEPTION_UNAVAILABLE", "KEEP_BASE_FLIGHT_CONTROL", "STOP_INTELLIGENT_INSPECTION"
            reason = "Perception fault is isolated from the independent base flight-control request"
        elif faults:
            self.state, self.request_action, self.task_action = "WARNING", "WARN_OPERATOR_KEEP_BASE_CONTROL", "REVIEW_INSPECTION"
            reason = "Low SOC or GNSS unhealthy with currently valid position; review without autonomous manoeuvre"
        else:
            self.state, self.request_action, self.task_action = "NORMAL", "KEEP_BASE_FLIGHT_CONTROL", "INSPECTION_ALLOWED"
            reason = "Initial complete valid sample" if first_valid else "No safety fault observed"
        # Partial restoration must not weaken an already interrupted task into a
        # mere warning/perception status and bypass acknowledgement. Capability
        # degradation can still move between return/hold/manual/land/abort paths.
        interrupted_states = {"MISSION_ABORT", "RETURN_HOME", "HOVER", "EMERGENCY_LAND", "MANUAL_CONTROL", "PERCEPTION_UNAVAILABLE"}
        if previous_latches - faults and previous in interrupted_states and self.state in {"NORMAL", "WARNING", "PERCEPTION_UNAVAILABLE"}:
            self.state, self.request_action, self.task_action = previous, "RECOVERY_PENDING_OPERATOR_ACK", "STOP_INSPECTION"
            reason = "Partial fault recovery cannot downgrade an interrupted task without operator acknowledgement"
        return self._record(observation, previous, True, faults, reason)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--input", type=Path, required=True, help="JSON list of complete synthetic observations; no flight-device input")
    args = parser.parse_args(argv)
    machine = SafetyMachine(load_safety_config(args.config))
    observations = json.loads(args.input.read_text(encoding="utf-8-sig"))
    if not isinstance(observations, list): parser.error("Input must be a list of synthetic observations")
    for observation in observations: machine.step(observation)
    print(json.dumps({"evidence_status": "REAL SOFTWARE RESULT / SIMULATED SOFTWARE TEST", "history": machine.history}, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
