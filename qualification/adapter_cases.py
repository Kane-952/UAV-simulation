"""Original synthetic inputs and hand-specified expectations from the competition suite."""

def observation(**changes):
    data = {
        "timestamp_s": 100.0,
        "airborne": True,
        "fc_healthy": True,
        "basic_control_available": True,
        "gnss_healthy": True,
        "global_position_valid": True,
        "local_position_valid": True,
        "height_estimate_valid": True,
        "home_valid": True,
        "return_path_safe": True,
        "pilot_link_available": True,
        "camera_ok": True,
        "ai_module_ok": True,
        "payload_latched": True,
        "battery_soc_fraction": 0.8,
        "remaining_energy_Wh": 59.2,
        "return_energy_required_Wh": 2.0,
        "landing_energy_required_Wh": 0.5,
        "reserve_energy_Wh": 2.0,
        "mission_elapsed_s": 100.0,
        "operator_command": "NONE",
        "source": "PHASE3_HAND_SPECIFIED_SYNTHETIC_ADAPTER_CASE",
        "assumption": "Synthetic observations and independent energy gates for software mapping; no live telemetry, verified return energy, or operational thresholds.",
        "status": "SIMULATED",
    }
    data.update(changes)
    return data


def expected(state, mission, flight, inspection, accepted=True, mapping_accepted=True):
    return {"state": state, "mission_command": mission, "flight_command": flight,
            "inspection_command": inspection, "accepted_input": accepted,
            "mapping_accepted": mapping_accepted}


def case_definitions():
    return [
        ("AD01", "Healthy base mission", [observation()], [expected("NORMAL", "CONTINUE_BASE_MISSION", "KEEP_BASE_CONTROL", "INSPECTION_ALLOWED")]),
        ("AD02", "SOC warning threshold remains warning", [observation(battery_soc_fraction=0.15, remaining_energy_Wh=11.1)], [expected("WARNING", "CONTINUE_WITH_WARNING", "KEEP_BASE_CONTROL", "REVIEW_INSPECTION")]),
        ("AD03", "Low battery at return level requests return", [observation(battery_soc_fraction=0.08, remaining_energy_Wh=5.92)], [expected("RETURN_HOME", "RETURN_HOME", "RETURN_HOME", "STOP_INSPECTION")]),
        ("AD04", "Communication loss waits full two-second grace", [observation(pilot_link_available=False), observation(timestamp_s=101.9, pilot_link_available=False), observation(timestamp_s=102.0, pilot_link_available=False)], [expected("HOVER", "PAUSE_MISSION", "HOLD_POSITION", "STOP_INSPECTION"), expected("HOVER", "PAUSE_MISSION", "HOLD_POSITION", "STOP_INSPECTION"), expected("RETURN_HOME", "RETURN_HOME", "RETURN_HOME", "STOP_INSPECTION")]),
        ("AD05", "Synthetic mission failure maps abort and guarded exit", [observation(operator_command="REQUEST_MISSION_ABORT", source="PHASE3_SIMULATED_MISSION_FAILURE_EVENT")], [expected("MISSION_ABORT", "MISSION_ABORT", "RETURN_HOME", "STOP_INSPECTION")]),
        ("AD06", "AI failure stops only intelligent inspection", [observation(ai_module_ok=False)], [expected("PERCEPTION_UNAVAILABLE", "CONTINUE_BASE_MISSION", "KEEP_BASE_CONTROL", "STOP_INTELLIGENT_INSPECTION")]),
        ("AD07", "Missing home forbids return request", [observation(battery_soc_fraction=0.08, remaining_energy_Wh=5.92, home_valid=False)], [expected("MANUAL_CONTROL", "PAUSE_MISSION", "REQUEST_OPERATOR_CONTROL", "STOP_INSPECTION")]),
        ("AD08", "Insufficient return energy permits only guarded landing", [observation(remaining_energy_Wh=3.0)], [expected("EMERGENCY_LAND", "MISSION_ABORT", "LAND", "STOP_INSPECTION")]),
        ("AD09", "FC failure cannot imply autonomous flight action", [observation(fc_healthy=False)], [expected("MISSION_ABORT", "MISSION_ABORT", "NONE", "STOP_INSPECTION")]),
        ("AD10", "Observed recovery cannot replay locked return request", [observation(battery_soc_fraction=0.08, remaining_energy_Wh=5.92), observation(timestamp_s=101.0)], [expected("RETURN_HOME", "RETURN_HOME", "RETURN_HOME", "STOP_INSPECTION"), expected("RETURN_HOME", "HOLD_MISSION", "NONE", "STOP_INSPECTION")]),
        ("AD11", "Critical battery plus FC failure requires ground reset", [observation(battery_soc_fraction=0.03, remaining_energy_Wh=2.22, fc_healthy=False), observation(timestamp_s=101.0, operator_command="ACKNOWLEDGE_RECOVERY")], [expected("MISSION_ABORT", "MISSION_ABORT", "NONE", "STOP_INSPECTION"), expected("MISSION_ABORT", "HOLD_MISSION", "NONE", "STOP_INSPECTION")]),
        ("AD12", "Rejected backward time cannot replay the old flight request", [observation(battery_soc_fraction=0.08, remaining_energy_Wh=5.92), observation(timestamp_s=99.0)], [expected("RETURN_HOME", "RETURN_HOME", "RETURN_HOME", "STOP_INSPECTION"), expected("RETURN_HOME", "REJECT_INPUT", "NONE", "PAUSE_UNTRUSTED_INPUT", accepted=False, mapping_accepted=False)]),
    ]
