"""Original synthetic inputs and hand-specified expectations from the competition suite."""

TEST_SOURCE = {
    "source": "HAND_SPECIFIED_SYNTHETIC_SCENARIOS",
    "assumption": "All observations, times, SOC and energy values below are artificial software stimuli. Expected states/actions are manually declared; no sensor, flight or human field observation.",
    "status": "SIMULATED SOFTWARE TEST",
}


def observation(**overrides):
    # Numeric fixture values all inherit TEST_SOURCE; they are not design defaults.
    value = dict(timestamp_s=0, airborne=True, battery_soc_fraction=.80,
                 remaining_energy_Wh=30, return_energy_required_Wh=6,
                 landing_energy_required_Wh=1, reserve_energy_Wh=2,
                 mission_elapsed_s=0, fc_healthy=True, basic_control_available=True,
                 gnss_healthy=True, global_position_valid=True, local_position_valid=True,
                 height_estimate_valid=True, home_valid=True, return_path_safe=True,
                 pilot_link_available=True, camera_ok=True, ai_module_ok=True,
                 payload_latched=True, operator_command="NONE", **TEST_SOURCE)
    value.update(overrides)
    return value


def case_definitions():
    # Each expected pair is an external oracle, not obtained from SafetyMachine.
    return [
        ("S01", "Complete healthy initial observation", [observation()], [("NORMAL", "KEEP_BASE_FLIGHT_CONTROL")]),
        ("S02", "15% warning boundary is inclusive", [observation(battery_soc_fraction=.15)], [("WARNING", "WARN_OPERATOR_KEEP_BASE_CONTROL")]),
        ("S03", "SOC immediately above warning boundary", [observation(battery_soc_fraction=.1501)], [("NORMAL", "KEEP_BASE_FLIGHT_CONTROL")]),
        ("S04", "8% return boundary with all return guards valid", [observation(battery_soc_fraction=.08)], [("RETURN_HOME", "RETURN_HOME_REQUEST")]),
        ("S05", "Critical boundary, partial recovery, forbidden in-air reset and ground confirmation", [observation(battery_soc_fraction=.05, remaining_energy_Wh=2), observation(timestamp_s=1, battery_soc_fraction=.10), observation(timestamp_s=2, operator_command="ACKNOWLEDGE_RECOVERY"), observation(timestamp_s=3, airborne=False, operator_command="ACKNOWLEDGE_RECOVERY")], [("EMERGENCY_LAND", "CONTROLLED_LAND_REQUEST"), ("EMERGENCY_LAND", "RECOVERY_PENDING_OPERATOR_ACK"), ("EMERGENCY_LAND", "RECOVERY_REQUIRES_GROUND_INSPECTION"), ("NORMAL", "KEEP_BASE_FLIGHT_CONTROL")]),
        ("S06", "Critical battery without local position requires pilot fallback", [observation(battery_soc_fraction=.04, local_position_valid=False)], [("MANUAL_CONTROL", "MANUAL_ALTITUDE_REQUEST")]),
        ("S07", "Exactly return energy plus reserve permits guarded RTH", [observation(battery_soc_fraction=.08, remaining_energy_Wh=8)], [("RETURN_HOME", "RETURN_HOME_REQUEST")]),
        ("S08", "Insufficient return energy forbids RTH; zero remaining energy cannot claim landing", [observation(remaining_energy_Wh=7.999), observation(timestamp_s=1, remaining_energy_Wh=0, pilot_link_available=False)], [("EMERGENCY_LAND", "CONTROLLED_LAND_REQUEST"), ("MISSION_ABORT", "NO_SAFE_AUTONOMY_DEMONSTRATED")]),
        ("S09", "Pilot-link loss starts a remembered grace hold", [observation(pilot_link_available=False)], [("HOVER", "LOCAL_HOLD_REQUEST")]),
        ("S10", "Repeated loss does not restart grace; RTH at 2 seconds", [observation(pilot_link_available=False), observation(timestamp_s=1, pilot_link_available=False), observation(timestamp_s=2, pilot_link_available=False)], [("HOVER", "LOCAL_HOLD_REQUEST"), ("HOVER", "LOCAL_HOLD_REQUEST"), ("RETURN_HOME", "RETURN_HOME_REQUEST")]),
        ("S11", "Observed link recovery alone cannot restart mission", [observation(pilot_link_available=False), observation(timestamp_s=1)], [("HOVER", "LOCAL_HOLD_REQUEST"), ("HOVER", "RECOVERY_PENDING_OPERATOR_ACK")]),
        ("S12", "Link recovery with explicit acknowledgement permits normal state", [observation(pilot_link_available=False), observation(timestamp_s=1, operator_command="ACKNOWLEDGE_RECOVERY")], [("HOVER", "LOCAL_HOLD_REQUEST"), ("NORMAL", "KEEP_BASE_FLIGHT_CONTROL")]),
        ("S13", "Global position failure with healthy pilot/basic control", [observation(gnss_healthy=False, global_position_valid=False)], [("MANUAL_CONTROL", "MANUAL_ALTITUDE_REQUEST")]),
        ("S14", "GNSS health differs from current fused position validity", [observation(gnss_healthy=False)], [("WARNING", "WARN_OPERATOR_KEEP_BASE_CONTROL")]),
        ("S15", "No global position or pilot; local/height permits temporary hold", [observation(gnss_healthy=False, global_position_valid=False, pilot_link_available=False)], [("HOVER", "LOCAL_HOLD_REQUEST")]),
        ("S16", "Position-loss hold expires at 3 seconds then local land request", [observation(gnss_healthy=False, global_position_valid=False, pilot_link_available=False), observation(timestamp_s=3, gnss_healthy=False, global_position_valid=False, pilot_link_available=False)], [("HOVER", "LOCAL_HOLD_REQUEST"), ("EMERGENCY_LAND", "CONTROLLED_LAND_REQUEST")]),
        ("S17", "No global/local position or pilot cannot claim safe autonomous landing", [observation(gnss_healthy=False, global_position_valid=False, local_position_valid=False, pilot_link_available=False)], [("MISSION_ABORT", "NO_SAFE_AUTONOMY_DEMONSTRATED")]),
        ("S18", "Camera failure stops intelligent data task without flight manoeuvre", [observation(camera_ok=False)], [("PERCEPTION_UNAVAILABLE", "KEEP_BASE_FLIGHT_CONTROL")]),
        ("S19", "AI process failure does not control basic flight", [observation(ai_module_ok=False)], [("PERCEPTION_UNAVAILABLE", "KEEP_BASE_FLIGHT_CONTROL")]),
        ("S20", "Perception recovery without acknowledgement stays interrupted", [observation(ai_module_ok=False), observation(timestamp_s=1)], [("PERCEPTION_UNAVAILABLE", "KEEP_BASE_FLIGHT_CONTROL"), ("PERCEPTION_UNAVAILABLE", "RECOVERY_PENDING_OPERATOR_ACK")]),
        ("S21", "Perception recovery requires healthy observations plus acknowledgement", [observation(camera_ok=False), observation(timestamp_s=1, camera_ok=False, operator_command="ACKNOWLEDGE_RECOVERY"), observation(timestamp_s=2, operator_command="ACKNOWLEDGE_RECOVERY")], [("PERCEPTION_UNAVAILABLE", "KEEP_BASE_FLIGHT_CONTROL"), ("PERCEPTION_UNAVAILABLE", "KEEP_BASE_FLIGHT_CONTROL"), ("NORMAL", "KEEP_BASE_FLIGHT_CONTROL")]),
        ("S22", "Unlatched ground payload prevents launch", [observation(airborne=False, payload_latched=False, operator_command="TAKEOFF_REQUEST")], [("MISSION_ABORT", "BLOCK_TAKEOFF")]),
        ("S23", "Airborne payload fault latches, forbids in-air reset, then ground acknowledgement", [observation(payload_latched=False), observation(timestamp_s=1, operator_command="ACKNOWLEDGE_RECOVERY"), observation(timestamp_s=2, airborne=False, operator_command="ACKNOWLEDGE_RECOVERY")], [("RETURN_HOME", "RETURN_HOME_REQUEST"), ("RETURN_HOME", "RECOVERY_REQUIRES_GROUND_INSPECTION"), ("NORMAL", "KEEP_BASE_FLIGHT_CONTROL")]),
        ("S24", "Mission timeout terminates task with a separate guarded exit request", [observation(mission_elapsed_s=600)], [("MISSION_ABORT", "RETURN_AFTER_ABORT_REQUEST")]),
        ("S25", "Failed FC with apparently good positions cannot claim control", [observation(fc_healthy=False)], [("MISSION_ABORT", "NO_SAFE_AUTONOMY_DEMONSTRATED")]),
        ("S26", "Link loss action takes precedence over AI failure but preserves both faults", [observation(ai_module_ok=False, pilot_link_available=False), observation(timestamp_s=2, ai_module_ok=False, pilot_link_available=False)], [("HOVER", "LOCAL_HOLD_REQUEST"), ("RETURN_HOME", "RETURN_HOME_REQUEST")]),
        ("S27", "Return-level battery with missing global position or height cannot unconditionally return", [observation(battery_soc_fraction=.08, gnss_healthy=False, global_position_valid=False), observation(timestamp_s=1, battery_soc_fraction=.08, height_estimate_valid=False)], [("MANUAL_CONTROL", "MANUAL_ALTITUDE_REQUEST"), ("MANUAL_CONTROL", "MANUAL_STABILIZED_REQUEST")]),
        ("S28", "Critical battery plus unavailable basic control forbids autonomous landing", [observation(battery_soc_fraction=.02, basic_control_available=False)], [("MISSION_ABORT", "NO_SAFE_AUTONOMY_DEMONSTRATED")]),
        ("S29", "Reject NaN startup, backwards time, unknown command, missing field, zero estimates, bool and NaN energies", [observation(battery_soc_fraction=float("nan")), observation(timestamp_s=1), observation(timestamp_s=.5), observation(timestamp_s=2, operator_command="AUTO_SAFE_LAND"), {k: v for k, v in observation(timestamp_s=3).items() if k != "remaining_energy_Wh"}, observation(timestamp_s=4, landing_energy_required_Wh=0), observation(timestamp_s=5, battery_soc_fraction=True), observation(timestamp_s=6, remaining_energy_Wh=float("nan")), observation(timestamp_s=7, return_energy_required_Wh=float("nan")), observation(timestamp_s=8, return_energy_required_Wh=0)], [("MISSION_ABORT", "BLOCK_TAKEOFF_NO_VALID_INPUT"), ("NORMAL", "KEEP_BASE_FLIGHT_CONTROL"), ("NORMAL", "NO_NEW_FLIGHT_ACTION_REJECTED_INPUT"), ("NORMAL", "NO_NEW_FLIGHT_ACTION_REJECTED_INPUT"), ("NORMAL", "NO_NEW_FLIGHT_ACTION_REJECTED_INPUT"), ("NORMAL", "NO_NEW_FLIGHT_ACTION_REJECTED_INPUT"), ("NORMAL", "NO_NEW_FLIGHT_ACTION_REJECTED_INPUT"), ("NORMAL", "NO_NEW_FLIGHT_ACTION_REJECTED_INPUT"), ("NORMAL", "NO_NEW_FLIGHT_ACTION_REJECTED_INPUT"), ("NORMAL", "NO_NEW_FLIGHT_ACTION_REJECTED_INPUT")]),
        ("S30", "Explicit pilot takeover is remembered and recovery acknowledgement is necessary", [observation(), observation(timestamp_s=1, operator_command="REQUEST_MANUAL"), observation(timestamp_s=2), observation(timestamp_s=3, operator_command="ACKNOWLEDGE_RECOVERY")], [("NORMAL", "KEEP_BASE_FLIGHT_CONTROL"), ("MANUAL_CONTROL", "MANUAL_CONTROL_REQUEST"), ("MANUAL_CONTROL", "RECOVERY_PENDING_OPERATOR_ACK"), ("NORMAL", "KEEP_BASE_FLIGHT_CONTROL")]),
    ]
