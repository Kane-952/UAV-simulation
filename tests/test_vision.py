import unittest
from qualification.common import read_json
from qualification.evaluate import evaluate
from qualification.vision import PREDICTIONS, SAMPLES, compare


class VisionTests(unittest.TestCase):
    def test_pilot_comparison(self):
        rows = compare()
        self.assertEqual([(r["tp"], r["fp"], r["fn"]) for r in rows],
                         [(13, 11, 5), (12, 8, 6), (12, 7, 6), (12, 4, 6), (9, 2, 9)])
        self.assertEqual({r["ap50_all_candidates"] for r in rows}, {0.71398483})

    def test_duplicate_sample(self):
        preds = read_json(PREDICTIONS)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            evaluate(preds + preds[:1], read_json(SAMPLES))

    def test_reject_missing_sample_even_if_no_detections(self):
        with self.assertRaises(ValueError):
            evaluate(read_json(PREDICTIONS)[:-1], read_json(SAMPLES))

    def test_class_id_does_not_override_bad_box(self):
        preds = read_json(PREDICTIONS)
        preds[0]["detections"][0]["bbox"] = [10, 10, 1, 1]
        with self.assertRaises(ValueError):
            evaluate(preds, read_json(SAMPLES))
