import unittest
from qualification.common import read_csv
from qualification.planning import PROGRAM, schedule, duration, registers


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.tasks = read_csv(PROGRAM / "work.csv")

    def test_links(self):
        self.assertEqual(len(registers()["interfaces"]), 10)

    def test_single_review_queue(self):
        rows = schedule(self.tasks)
        self.assertEqual(duration(rows), 9)
        self.assertEqual(next(row["queue_days"] for row in rows if row["id"] == "W06"), 2)
        for n in range(1, duration(rows) + 1):
            active = [r["role"] for r in rows if r["start"] <= n <= r["finish"]]
            self.assertEqual(len(active), len(set(active)))

    def test_second_review_lane(self):
        self.assertEqual(duration(schedule(self.tasks, 2)), 8)

    def test_slip(self):
        late = schedule(self.tasks, delay={"W02": 2})
        self.assertEqual(duration(late), 10)
        self.assertEqual(next(row["start"] for row in late if row["id"] == "W06"), 4)

    def test_cycle(self):
        self.tasks[0]["after"] = "W09"
        with self.assertRaisesRegex(ValueError, "cycle"):
            schedule(self.tasks)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            schedule(self.tasks, 0)
        with self.assertRaises(ValueError):
            schedule(self.tasks, delay={"W00": 4})
        with self.assertRaises(ValueError):
            schedule(self.tasks, delay={"W02": -1})
        self.tasks[0]["after"] = "missing"
        with self.assertRaisesRegex(ValueError, "Missing predecessor"):
            schedule(self.tasks)
