import unittest
from datetime import date

from qualification.common import DESIGN, read_json
from qualification.design import bill, indexed, review, screen
from qualification.quotes import TEMPLATE, assess, evaluate


class DesignTests(unittest.TestCase):
    def setUp(self):
        self.cfg = read_json(DESIGN)
        self.pack = indexed(self.cfg["battery_candidates"])["GEA504S60E5GT"]

    def test_bom_excludes_nested_mass_and_includes_reserve(self):
        rows = bill(self.cfg)
        self.assertEqual(len(rows), 24)
        self.assertAlmostEqual(sum(r["line_g"] for r in rows if r["parent"] == "aircraft"),
                               1428.155896, places=5)
        self.assertAlmostEqual(sum(r["line_g"] for r in rows if r["parent"] == "payload"),
                               indexed(rows)["payload"]["line_g"])

    def test_changed_child_fails_rollup(self):
        self.cfg["payload_interface"]["bom"][0]["mass_g"] += 1
        with self.assertRaisesRegex(ValueError, "roll-up"):
            bill(self.cfg)

    def test_duplicate_parts_fail(self):
        self.cfg["components"].append(self.cfg["components"][0])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            bill(self.cfg)

    def test_candidate_and_stress_results(self):
        _, rows, stress, summary = review()
        self.assertEqual([r["failed_gates"] for r in rows], ["endurance", "mass", ""])
        self.assertEqual([r["failed_gates"] for r in stress], ["", "", "mass", "", "", "endurance"])
        self.assertAlmostEqual(summary["saved_g"], 17.844104)
        self.assertAlmostEqual(stress[-1]["sizing_min"], 9.443195)

    def test_mass_before_rounding(self):
        self.assertEqual(screen(self.cfg, self.pack, 1032)["result"], "PASS")
        self.assertEqual(screen(self.cfg, self.pack, 1032.0001)["result"], "FAIL")

    def test_reject_wrong_voltage(self):
        self.pack["voltage_V"] = 15.2
        with self.assertRaisesRegex(ValueError, "Voltage"):
            screen(self.cfg, self.pack, 1010)

    def test_no_extrapolation(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            screen(self.cfg, self.pack, 4000)

    def test_fraction_bounds(self):
        for value in (0, -1, 1.01, float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                screen(self.cfg, self.pack, 1010, usable=value)


class QuoteTests(unittest.TestCase):
    """Artificial quote values are isolated test inputs."""
    def setUp(self):
        self.cfg = read_json(DESIGN)
        self.pack = indexed(self.cfg["battery_candidates"])["GEA504S60E5GT"]
        self.day = date(2026, 12, 19)
        self.row = dict(supplier_ref="TEST", quote_ref="TEST", quoted_on="2026-12-01",
                        valid_through="2026-12-19", price_cny_tax_incl="10", freight_cny="0",
                        moq_packs="1", delivered_days="2", connector="EC5",
                        installed_g="418", domestic_confirmed="YES")

    def quote(self, **kwargs):
        return assess({**self.row, **kwargs}, self.pack, 1010.155896, self.cfg, self.day,
                      date(2026, 12, 21))

    def test_blank_template(self):
        self.assertEqual([r["state"] for r in evaluate(TEMPLATE, self.day)], ["NO QUOTE"] * 3)

    def test_missing_freight_does_not_mean_free_shipping(self):
        self.assertEqual(self.quote(freight_cny="")["state"], "INCOMPLETE")

    def test_inclusive_dates_no_auto_approval(self):
        row = self.quote()
        self.assertEqual(row["state"], "ENGINEERING REVIEW")
        self.assertEqual(row["projected_arrival"], "2026-12-21")

    def test_moq_cost_and_late_delivery(self):
        row = self.quote(moq_packs="3", freight_cny="4.99", delivered_days="3")
        self.assertEqual(row["moq_order_cny"], "34.99")
        self.assertEqual(len(row["blockers"]), 2)

    def test_commercial_and_technical_blocks(self):
        for change in (dict(valid_through="2026-12-18"), dict(installed_g="440"),
                       dict(connector="XT60"), dict(domestic_confirmed="NO")):
            with self.subTest(change=change):
                self.assertEqual(self.quote(**change)["state"], "HOLD")

    def test_invalid_numbers(self):
        for change in (dict(price_cny_tax_incl="NaN"), dict(freight_cny="-1"),
                       dict(moq_packs="0"), dict(delivered_days="1.5"), dict(installed_g="inf")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.quote(**change)
