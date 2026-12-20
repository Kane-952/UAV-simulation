import json
import unittest

from qualification.common import ROOT, MISSION, read_csv, read_json
from qualification.crosscheck import check_trace, crosscheck


class TraceTests(unittest.TestCase):
    def setUp(self):
        folder = next((ROOT / "evidence/runs").glob("*_ai_failure"))
        self.flight = folder.name
        self.telemetry = read_csv(folder / "telemetry.csv")
        self.events = read_csv(folder / "events.csv")

    def check(self):
        return check_trace(self.flight, "ai_failure", self.telemetry, self.events, read_json(MISSION))

    def test_all_missions(self):
        rows = crosscheck()
        self.assertEqual(len(rows), 5)
        self.assertLessEqual(max(r["final_distance_m"] for r in rows), 3)

    def test_ack_without_actual_mode(self):
        for row in self.telemetry:
            if row["flight_mode"] == "RETURN_TO_LAUNCH":
                row["flight_mode"] = "HOLD"
        with self.assertRaisesRegex(ValueError, "airborne return"):
            self.check()

    def test_final_outside_home_tolerance(self):
        self.telemetry[-1].update(north_m="3.01", east_m="0")
        with self.assertRaisesRegex(ValueError, "Final state"):
            self.check()

    def test_final_armed(self):
        self.telemetry[-1]["armed"] = "True"
        with self.assertRaisesRegex(ValueError, "Final state"):
            self.check()

    def test_mixed_run(self):
        self.telemetry[5]["run_id"] = "foreign"
        with self.assertRaisesRegex(ValueError, "Mixed runs"):
            self.check()

    def test_missing_success_event(self):
        self.events = [x for x in self.events if x["event"] != "SAFETY_RTL_COMMAND_SUCCEEDED"]
        with self.assertRaisesRegex(ValueError, "mission sequence"):
            self.check()

    def test_bad_label(self):
        event = next(row for row in self.events if row["event"] == "SAFETY_INPUT_INJECTED")
        event["payload_json"] = json.dumps({"scenario": "LOW_ENERGY"})
        with self.assertRaisesRegex(ValueError, "Fault label"):
            self.check()

    def test_bad_hold_position(self):
        row = next(row for row in self.telemetry if float(row["elapsed_s"]) >= 30)
        row["north_m"] = "NaN"
        with self.assertRaisesRegex(ValueError, "waypoint tolerance"):
            self.check()

    def test_time_reversal(self):
        self.events[10]["elapsed_s"] = "0"
        with self.assertRaisesRegex(ValueError, "elapsed time"):
            self.check()
