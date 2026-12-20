import unittest
from qualification.common import MISSION, ROOT, read_json
from qualification.stations import compare, verify_receipt
from qualification.vision import SAMPLES, PREDICTIONS


class StationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = compare()

    def test_receipts_and_labels_are_separate(self):
        baseline = [r for r in self.rows if r["matched_receipts"]]
        self.assertEqual([r["matched_receipts"] for r in baseline], [3, 3, 3])
        self.assertEqual([(r["tp"], r["fp"], r["fn"]) for r in baseline],
                         [(1, 0, 0), (1, 1, 0), (0, 0, 1)])

    def test_thresholds(self):
        wp3 = [r for r in self.rows if r["waypoint"] == "WP3"]
        self.assertEqual([(r["threshold"], r["tp"], r["fp"]) for r in wp3],
                         [(0.25, 0, 0), (0.20, 0, 1), (0.01, 1, 2)])
        self.assertEqual([r["pilot_fp"] for r in wp3], [7, 8, 76])
        self.assertLess(wp3[0]["top_box_iou"], .1)
        self.assertLess(wp3[0]["best_score_iou_ge_50"], .012)

    def test_changed_prediction_with_same_count(self):
        key = read_json(MISSION)["waypoints"][1]["sample_id"]
        sample = next(s for s in read_json(SAMPLES)["samples"] if s["sample_id"] == key)
        outputs = next(r for r in read_json(PREDICTIONS) if r["sample_id"] == key)
        kept = [c for c in outputs["detections"] if c["confidence"] >= .25]
        batch = read_json(next((ROOT / "evidence/batches").glob("*/WP2.json")))
        batch["results"][0]["detections"][0]["bbox"][0] += 1
        with self.assertRaisesRegex(ValueError, "prediction drift"):
            verify_receipt(batch, sample, kept)
