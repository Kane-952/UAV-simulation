"""Supplier replies here are synthetic test inputs. None enter a published result."""
import unittest
from datetime import date

from qualification.platforms import assess, load, references, template


class SupplyTests(unittest.TestCase):
    def setUp(self):
        self.parts = load()
        self.replies = template(self.parts)
        self.as_of = date(2026, 12, 19)
        self.first = self.replies[0]

    def quote(self):
        for row in self.replies:
            row.update(status="QUOTED", line_cny_delivered="10.00", delivered_days="2",
                       valid_from="2026-12-01", valid_through="2026-12-31", reference="fixture")

    def assess(self, deadline=None):
        return assess(self.parts, self.replies, self.as_of, deadline)[0]

    def test_price_snapshots(self):
        self.assertEqual([row["listed_subtotal"] for row in references(self.parts)],
                         ["930.72", "1125.32", "", "33575.00", "4788.00"])

    def test_substitutions_are_mutually_exclusive(self):
        groups = {k: {r["id"][-2:]: r["item"] for r in self.parts if r["route"] == k} for k in "AR"}
        self.assertEqual({n for n in groups["A"] if groups["A"][n] != groups["R"][n]}, {"04", "08", "10"})
        self.assertFalse(any("RunCam" in v for v in groups["R"].values()))
        self.assertEqual(set(groups["R"]) - set(groups["A"]), {"16", "17", "18"})

    def test_missing_is_not_zero(self):
        item = self.assess()
        self.assertEqual((item["status"], item["total_cny"], item["arrival"]), ("HOLD", "", ""))

    def test_critical_part_and_budget(self):
        self.quote()
        self.first["delivered_days"] = "5"
        result = self.assess(date(2026, 12, 23))
        self.assertEqual((result["critical"], result["status"], result["total_cny"], result["arrival"]),
                         ("AIR-A01", "LATE", "150.00", "2026-12-24"))
        self.assertEqual(self.assess(date(2026, 12, 24))["status"], "REVIEW")

    def test_kit_no_double_counting(self):
        self.quote()
        self.first.update(status="INCLUDED", line_cny_delivered="0", reference="AIR-A02")
        self.replies[2].update(status="OWNED", line_cny_delivered="0", delivered_days="0")
        self.assertEqual(self.assess()["total_cny"], "130.00")
        self.first["reference"] = "AIR-B01"
        with self.assertRaisesRegex(ValueError, "parent"):
            self.assess()

    def test_expired(self):
        self.quote()
        self.first["valid_through"] = "2026-12-18"
        self.assertEqual(self.assess()["missing"], "AIR-A01")
        self.assertEqual(self.assess()["total_cny"], "")

    def test_invalid_costs(self):
        self.quote()
        for val in ("NaN", "-1", "0.001", "inf", "unknown", "0"):
            with self.subTest(val=val), self.assertRaises(ValueError):
                self.first["line_cny_delivered"] = val
                self.assess()

    def test_changed_quantity(self):
        self.first["units"] = "8"
        with self.assertRaisesRegex(ValueError, "scope"):
            self.assess()
