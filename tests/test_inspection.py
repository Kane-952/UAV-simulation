"""Regression and negative controls for the WP1 batch format incident."""
import unittest

from qualification.common import ROOT, MISSION, read_json
from qualification.inspection import parse_batch


class BatchTests(unittest.TestCase):
    def setUp(self):
        failure = read_json(ROOT / "evidence/failed_wp1.json")
        self.flight = failure["run_id"]
        self.wp = read_json(MISSION)["waypoints"][0]
        self.batch = read_json(ROOT / "evidence/batches" / self.flight / "WP1.json")
        self.error = next(e["detail"] for e in failure["events"] if e["event"] == "RUN_FAILED")

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            parse_batch(self.batch, self.flight, self.wp)

    def test_original_reader_reproduces_logged_failure(self):
        with self.assertRaises(KeyError) as caught:
            _ = self.batch["sample_id"]
        self.assertEqual(repr(caught.exception), self.error)

    def test_fixed_reader_accepts_original_batch(self):
        item = parse_batch(self.batch, self.flight, self.wp)
        self.assertEqual(len(item["detections"]), 1)

    def test_nine_accepted_batches_include_three_zero_detection_results(self):
        counts = []
        for run in sorted((ROOT / "evidence/runs").glob("*_inspection")):
            for wp in read_json(MISSION)["waypoints"]:
                batch = read_json(ROOT / "evidence/batches" / run.name / (wp["id"] + ".json"))
                item = parse_batch(batch, run.name, wp)
                counts.append(len(item["detections"]))
        self.assertEqual(counts, [1, 2, 0] * 3)

    def test_empty_results(self):
        self.batch.update(results=[], record_count=0)
        self.reject("exactly one")

    def test_missing_results(self):
        del self.batch["results"]
        self.reject("exactly one")

    def test_multiple_results(self):
        self.batch["results"] *= 2
        self.reject("exactly one")

    def test_sample_mismatch(self):
        self.batch["results"][0]["sample_id"] = "wrong"
        self.reject("Sample ID")

    def test_run_mismatch(self):
        self.batch["results"][0]["run_id"] = "another_run:WP1"
        self.reject("Run ID")

    def test_waypoint_context_mismatch(self):
        self.batch["results"][0]["workflow_context"]["waypoint_id"] = "WP2"
        self.reject("Workflow identity")

    def test_incorrect_source(self):
        self.batch["results"][0]["workflow_context"]["gazebo_camera_capture"] = True
        self.reject("Source mismatch")

    def test_missing_detection_list(self):
        del self.batch["results"][0]["detections"]
        self.reject("Malformed detections")

    def test_record_count_is_not_boolean(self):
        self.batch["record_count"] = True
        self.reject("record count")

    def test_wrong_number_of_detections(self):
        self.batch["detection_count"] = 99
        self.reject("Detection count")

    def test_corrupt_item(self):
        self.batch["results"] = [None]
        self.reject("Record schema")

    def test_unknown_schema(self):
        self.batch["schema_version"] = "2"
        self.reject("Unsupported result")
