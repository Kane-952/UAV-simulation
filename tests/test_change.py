import unittest
from qualification.change import compare_with_review
from qualification.common import read_json
from qualification.holdout import PROPOSAL, validate


class ChangeTests(unittest.TestCase):
    def test_change_removes_three_confirmed_boxes(self):
        impact = compare_with_review()
        self.assertEqual(len(impact), 19)
        removed = [r for r in impact if r["candidate_action"] == "REMOVE"]
        self.assertEqual(len(removed), 3)
        self.assertTrue(all(r["box_match"] == "FP" and r["review"] == "CONFIRMED" for r in removed))

    def test_unknown_review_remains_open(self):
        kept = [r["review"] for r in compare_with_review() if r["candidate_action"] == "KEEP"]
        self.assertEqual(kept.count("PENDING"), 1)
        self.assertEqual(kept.count("REJECTED"), 2)

    def test_proposed_set_is_disjoint(self):
        self.assertEqual(validate(read_json(PROPOSAL)), 119)

    def test_reused_id_is_rejected(self):
        data = read_json(PROPOSAL)
        data["candidates"][0]["sample_id"] = "001083f05db4352b"
        with self.assertRaisesRegex(ValueError, "pilot ID"):
            validate(data)
