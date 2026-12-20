"""Repeat the original 30 policy cases and 12 command mapping cases in memory."""
from safety.state_machine import SafetyMachine, STATES, load_safety_config
from simulation.mission_command_adapter import MissionCommandAdapter

from . import adapter_cases, rule_cases
from .common import DESIGN, require

REQUIRED_FAULTS = {
    "LOW_BATTERY", "CRITICAL_BATTERY", "COMMUNICATION_LOSS", "GNSS_POSITION_FAILURE",
    "CAMERA_FAILURE", "AI_MODULE_FAILURE", "PAYLOAD_DETACHMENT", "MISSION_TIMEOUT",
    "FLIGHT_CONTROLLER_FAILURE",
}


def exercise():
    rows = []
    seen_states, seen_faults = set(), set()
    policy = load_safety_config(DESIGN)
    for case_id, title, observations, expected in rule_cases.case_definitions():
        machine = SafetyMachine(policy)
        for index, (obs, target) in enumerate(zip(observations, expected, strict=True), 1):
            output = machine.step(obs)
            state, action = output["state"], output["request_action"]
            require((state, action) == target, f"{case_id} step {index}: {state}, {action}")
            require(output["actuator_interface"] == "NONE"
                    and output["flight_action_executed"] is False, case_id)
            require(output["history_index"] == index - 1, case_id)
            if action == "RETURN_HOME_REQUEST":
                reserve = max(obs["reserve_energy_Wh"], policy["minimum_energy_reserve_Wh"]["value"])
                require(obs["global_position_valid"] and obs["home_valid"] and obs["return_path_safe"]
                        and obs["height_estimate_valid"] and obs["basic_control_available"]
                        and obs["fc_healthy"] and obs["remaining_energy_Wh"] >=
                        obs["return_energy_required_Wh"] + reserve, f"{case_id}: return guard")
            if action == "CONTROLLED_LAND_REQUEST":
                require(all(obs[key] for key in ("fc_healthy", "basic_control_available",
                                                 "local_position_valid", "height_estimate_valid")),
                        f"{case_id}: land guard")
            seen_states.add(state)
            seen_faults.update(output["active_faults"])
        rows.append(dict(case_id=case_id, group="Policy", scenario=title,
                         steps=len(observations), outcome="PASS"))
    require(seen_states == STATES and REQUIRED_FAULTS <= seen_faults, "Policy coverage changed")
    for case_id, title, observations, expected in adapter_cases.case_definitions():
        adapter = MissionCommandAdapter(DESIGN, "offline-" + case_id)
        for index, (obs, target) in enumerate(zip(observations, expected, strict=True), 1):
            record = adapter.step(obs)
            safety, mapped = record["safety_output"], record["adapter_output"]
            actual = {key: safety[key] if key in {"state", "accepted_input"} else mapped[key]
                      for key in target}
            require(actual == target, f"{case_id} step {index}: {actual}")
            require(not any(mapped[k] for k in ("command_executed", "flight_action_executed",
                                                "px4_connected", "ai_flight_stream_synchronized"))
                    and mapped["actuator_interface"] == "NONE", case_id)
            for command, key in (("RETURN_HOME", "return_allowed"), ("LAND", "land_allowed")):
                require(mapped["flight_command"] != command or mapped["capability_guards"][key],
                        f"{case_id}: unsafe request")
        rows.append(dict(case_id=case_id, group="Adapter", scenario=title,
                         steps=len(observations), outcome="PASS"))
    require(len(rows) == len({row["case_id"] for row in rows}) == 42, "Expected 42 cases")
    for group, cases, steps in (("Policy", 30, 58), ("Adapter", 12, 17)):
        selected = [row for row in rows if row["group"] == group]
        require(len(selected) == cases and sum(row["steps"] for row in selected) == steps, group)
    return rows
