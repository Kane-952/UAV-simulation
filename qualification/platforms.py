"""Compare catalog scope and full, dated domestic quotes without guessing missing costs."""
import argparse
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .common import ROOT, read_csv, require, csv_bytes
from .design import indexed

PARTS = ROOT / "sourcing/aircraft.csv"
ROUTES = {"A": "S500 V2 + RunCam", "R": "S500 V2 + D435", "B": "P450 supplier package",
          "C": "Matrice 4E + AL1", "D": "Mini 5 Pro imaging"}
FIELDS = ("status", "line_cny_delivered", "delivered_days", "valid_from", "valid_through", "reference")


def money(value):
    try:
        amount = Decimal(value)
        require(amount.is_finite() and 0 <= amount < 10**9 and
                amount == amount.quantize(Decimal("0.01")), "Invalid CNY amount")
    except InvalidOperation as exc:
        raise ValueError("Invalid decimal amount") from exc
    return amount


def load():
    parts = indexed(read_csv(PARTS))
    require({p["route"] for p in parts.values()} == ROUTES.keys(), "Incomplete route coverage")
    for key, item in parts.items():
        require(key.startswith("AIR-" + item["route"]) and int(item["units"]) > 0
                and item["label_zh"].strip() and item["confirm"].strip(),
                f"Bad hardware row {key}")
        require(item["basis"] in {"Quote", "Retail", "Catalog"}, "Price source")
        if item["basis"] == "Quote":
            require(not item["currency"] and not item["unit_reference"], "Unverified price")
        else:
            require(item["currency"] in {"USD", "CNY"} and money(item["unit_reference"]) > 0
                    and item["source"].startswith("https://"), "Catalog source")
    return list(parts.values())


def references(parts):
    rows = []
    for key, name in ROUTES.items():
        group = [r for r in parts if r["route"] == key]
        priced = [r for r in group if r["unit_reference"]]
        currencies = {r["currency"] for r in priced}
        require(len(currencies) <= 1, "Do not mix currencies in a subtotal")
        total = sum(money(r["unit_reference"]) * int(r["units"]) for r in priced)
        rows.append(dict(route=key, option=name, listed_lines=len(priced), total_lines=len(group),
                         currency=next(iter(currencies), ""), listed_subtotal=f"{total:.2f}" if priced else "",
                         missing_lines=len(group)-len(priced), checked_on="2026-12-19",
                         domestic_status="REQUEST TERMS"))
    return rows


def template(parts):
    return [dict(id=p["id"], item=p["item"], units=p["units"], **dict.fromkeys(FIELDS, "")) for p in parts]


def assess(parts, responses, as_of, need_by=None):
    """All parts ordered together. Arrival is the slowest complete line, not flight readiness."""
    require(not need_by or need_by >= as_of, "Need-by precedes review")
    source = indexed(responses)
    require(source.keys() == indexed(parts).keys(), "Quote rows do not match the procurement list")
    result = []
    for route in ROUTES:
        total, delay = Decimal("0.00"), 0
        unresolved = []
        dates = []
        for part in parts:
            if part["route"] != route:
                continue
            key = part["id"]
            row = source[key]
            require(all(row.get(k) == part[k] for k in ("item", "units")) and
                    set(row) == {"id", "item", "units", *FIELDS}, "Changed quote scope")
            state = row["status"].strip().upper()
            require(state in {"", "QUOTED", "INCLUDED", "OWNED", "HOLD"}, "Unknown supply status")
            if state in {"", "HOLD"} or any(not row[k].strip() for k in FIELDS):
                unresolved.append(key)
                continue
            start, end = (date.fromisoformat(row[k]) for k in ("valid_from", "valid_through"))
            days = int(row["delivered_days"])
            value = money(row["line_cny_delivered"])
            require(start <= end and 0 <= days <= 3650, "Quote validity or lead time")
            require((value > 0) == (state == "QUOTED"), "Use zero only for included or owned lines")
            require(state != "OWNED" or days == 0, "Owned item has a nonzero lead time")
            if not start <= as_of <= end:
                unresolved.append(key)
                continue
            if state == "INCLUDED":
                parent = source.get(row["reference"])
                require(parent and parent["id"].startswith("AIR-"+route)
                        and parent["status"].strip().upper() == "QUOTED"
                        and parent["delivered_days"] == row["delivered_days"],
                        "Included line requires a quoted parent and the same lead time")
            total += value
            delay = max(delay, days)
            dates.append((days, key))
        arrival = as_of + timedelta(days=delay)
        complete = not unresolved
        result.append(dict(route=route,
                           status="HOLD" if not complete else "LATE" if need_by and arrival > need_by else "REVIEW",
                           total_cny=str(total) if complete else "", arrival=arrival.isoformat() if complete else "",
                           critical=" ".join(k for days, k in dates if days == delay) if complete else "",
                           missing=" ".join(unresolved)))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--template", type=Path, help="Create a private CSV without overwriting any replies")
    group.add_argument("--quotes", type=Path)
    parser.add_argument("--as-of", type=date.fromisoformat)
    parser.add_argument("--need-by", type=date.fromisoformat)
    args = parser.parse_args()
    try:
        parts = load()
        if args.template:
            args.template.parent.mkdir(parents=True, exist_ok=True)
            with args.template.open("xb") as output:
                output.write(csv_bytes(template(parts)))
            print("Created", args.template)
        elif args.quotes:
            require(args.as_of, "Missing --as-of")
            print(csv_bytes(assess(parts, read_csv(args.quotes), args.as_of, args.need_by)).decode(), end="")
        else:
            print(csv_bytes(references(parts)).decode(), end="")
    except (OSError, ValueError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
