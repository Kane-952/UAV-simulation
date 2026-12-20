"""Offline RFQ completeness and schedule check. No supplier contact or purchasing."""
import argparse
import math
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .common import DESIGN, ROOT, read_csv, read_json, require
from .design import indexed, review, screen

TEMPLATE = ROOT / "sourcing/rfq.csv"


def assess(row, pack, fixed_g, cfg, as_of, need_by=None):
    require(as_of.year > 0 and (not need_by or need_by >= as_of), "Need-by date precedes review")
    fields = [key for key in read_csv(TEMPLATE)[0] if key != "sku"]
    missing = [key for key in fields if not row.get(key, "").strip()]
    if missing:
        return {"sku": pack["id"], "state": "NO QUOTE" if len(missing) == len(fields)
                else "INCOMPLETE", "missing": missing}
    try:
        start = date.fromisoformat(row["quoted_on"])
        end = date.fromisoformat(row["valid_through"])
        price, freight = (Decimal(row[k]) for k in ("price_cny_tax_incl", "freight_cny"))
        moq, days = int(row["moq_packs"]), int(row["delivered_days"])
        mass = float(row["installed_g"])
        arrival = as_of + timedelta(days=days)
    except (ValueError, OverflowError, InvalidOperation) as exc:
        raise ValueError("Invalid date, cost or quantity") from exc
    require(start <= end and price.is_finite() and freight.is_finite()
            and price > 0 and freight >= 0 and moq >= 1 and days >= 0
            and mass > 0 and math.isfinite(mass), "Invalid quote ranges")
    require(row["domestic_confirmed"] in {"YES", "NO"}, "Use YES or NO for domestic delivery")
    blockers = []
    if not start <= as_of <= end:
        blockers.append("quote outside validity")
    if moq > 1:
        blockers.append("MOQ exceeds one pack")
    if need_by and arrival > need_by:
        blockers.append("arrival after need-by date")
    if row["domestic_confirmed"] != "YES":
        blockers.append("domestic delivery unconfirmed")
    if row["connector"] != pack["connector"]:
        blockers.append("variant mismatch")
    if row["connector"] != "EC5":
        blockers.append("connector review")
    if pack["id"] == "GNB45004S110A":
        blockers.append("resolve published connector conflict")
    design = screen(cfg, {**pack, "mass_g": mass}, fixed_g)
    if design["result"] != "PASS":
        blockers.append(design["failed_gates"])
    return dict(sku=pack["id"], state="HOLD" if blockers else "ENGINEERING REVIEW",
                blockers=blockers, moq_order_cny=str((price*moq + freight).quantize(Decimal("0.01"))),
                projected_arrival=arrival.isoformat(), sizing_min=design["sizing_min"])


def evaluate(path, as_of, need_by=None):
    cfg = read_json(DESIGN)
    candidates = indexed(cfg["battery_candidates"])
    data = indexed(read_csv(path), "sku")
    require(data.keys() == candidates.keys(), "Expected one row per candidate SKU")
    require(list(next(iter(data.values()))) == list(read_csv(TEMPLATE)[0]), "RFQ schema mismatch")
    fixed = math.fsum(row["line_g"] for row in review()[0]
                      if row["parent"] == "aircraft" and row["id"] != "battery")
    return [assess(row, candidates[key], fixed, cfg, as_of, need_by) for key, row in data.items()]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--as-of", type=date.fromisoformat, required=True)
    parser.add_argument("--need-by", type=date.fromisoformat)
    args = parser.parse_args()
    try:
        for result in evaluate(args.file, args.as_of, args.need_by):
            print(result["sku"], result["state"], ", ".join(result.get("blockers", [])))
            if "moq_order_cny" in result:
                print("  MOQ cost in CNY", result["moq_order_cny"],
                      "Projected arrival", result["projected_arrival"])
            elif result["state"] == "INCOMPLETE":
                print("  Missing", ", ".join(result["missing"]))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
