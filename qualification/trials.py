"""Prepare or audit a private G6 dossier after a flight. No aircraft connection."""
import argparse
import csv
import hashlib
import math
import re
from datetime import date
from pathlib import Path

from bench.capture import manifest_hash, verify
from bench.receipt import rows_for
from .common import ROOT, read_csv, read_json, require

FORM = ROOT / "program/sortie-form.csv"
KEYS = FORM.read_text(encoding="utf-8-sig").strip().split(",")
CHECKS = ("cg_checked", "attachment_checked", "link_and_rid_checked",
          "weather_checked", "landed_normally", "postflight_checked")
SETUP = ("aircraft_revision", "configuration", "firmware", "allowed_mass_g")


def digest(path):
    require(path.is_file() and path.stat().st_size > 0 and not path.is_symlink(),
            f"Missing, empty or linked file: {path.name}")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def one(folder, pattern):
    files = sorted(folder.glob(pattern))
    require(len(files) == 1, f"{folder.name} requires one {pattern}")
    return files[0]


def evidence(folder):
    ident = folder.name
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", ident) and not folder.is_symlink(),
            "Use a local directory and a simple sortie ID")
    doc = verify(folder)
    manifest = manifest_hash(folder)
    report = folder / "detections.json"
    report_hash = digest(report)
    detection = read_json(report)
    receipt = folder / "bench-record.csv"
    digest(receipt)
    signed = read_csv(receipt)
    require(len(signed) == 3, "Expected three receipt rows")
    sizes = [(int(r["width_px"]), int(r["height_px"])) for r in signed]
    require(all(min(x, y) > 0 for x, y in sizes), "Invalid image dimensions")
    expected = rows_for(doc, detection, sizes, manifest)
    for row, auto in zip(signed, expected, strict=True):
        for key, value in auto.items():
            if key not in ("date", "verdict"):
                require(row.get(key) == str(value), f"{ident} receipt mismatch: {key}")
    log = one(folder, "log.*")
    recording = doc.get("recording", {}).get("sha256", "")
    if recording:
        require(digest(one(folder, "recording.*")) == recording, f"{ident} recording mismatch")
    packet = dict(run_id=ident, log_ref=f"{ident}/{log.name}", log_sha256=digest(log),
                  recording_sha256=recording, manifest_sha256=manifest,
                  report_ref=f"{ident}/{report.name}", report_sha256=report_hash)
    packet.update({f"p{i}_ref": f"{ident}/P{i}.jpg" for i in range(1, 4)})
    tokens = [packet["log_sha256"], doc["session"], *[f["sha256"] for f in doc["frames"]]]
    if recording:
        tokens.append(recording)
    return packet, tokens, signed


def draft(folder):
    directories = sorted(p for p in folder.iterdir() if p.is_dir())
    require(directories, "No sortie folders found")
    rows = [dict(**evidence(d)[0], disposition="HOLD") for d in directories]
    output = folder / "sorties.csv"
    with output.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=KEYS)
        writer.writeheader()
        writer.writerows(rows)
    return output


def measurements(row):
    require(all(v.strip() for k, v in row.items() if k not in {"recording_sha256", "issue_ref"}),
            f"Complete the review for {row['run_id']}")
    date.fromisoformat(row["date_local"])
    require(all(row[n] == "YES" for n in CHECKS), "Unconfirmed operator check")
    start, end, reserve, mass, allowed, duration = (
        float(row[k]) for k in ("start_soc_pct", "end_soc_pct", "reserve_floor_pct",
                                "takeoff_mass_g", "allowed_mass_g", "flight_seconds"))
    require(0 < reserve <= end <= start <= 100, "Battery record or planned reserve")
    require(0 < mass <= allowed and math.isfinite(allowed), "Mass record or limit")
    require(math.isfinite(duration) and duration > 0, "Invalid duration")
    return duration


def audit(path):
    rows = read_csv(path)
    require(list(rows[0]) == KEYS, "Sortie column mismatch")
    ids = [r["run_id"] for r in rows]
    folders = {p.name: p for p in path.parent.iterdir() if p.is_dir()}
    require(len(set(ids)) == len(ids) and set(ids) == folders.keys(), "Sortie inventory mismatch")
    seen, configs, times, pending = set(), set(), [], []
    for row in rows:
        ident = row["run_id"]
        state = row["disposition"]
        require(state in ("HOLD", "REVIEWED", "SUPERSEDED"), f"{ident} disposition")
        if state == "SUPERSEDED":
            require(row["issue_ref"].strip() and row["reviewer_ref"].strip(),
                    "Document the disposition of each superseded sortie")
            continue
        if state != "REVIEWED":
            pending.append(ident)
            continue
        packet, tokens, signed = evidence(folders[ident])
        require(all(row[k] == v for k, v in packet.items()), f"Changed evidence for {ident}")
        require(all(r["human_decision"] in {"CONFIRMED", "CLEAR", "CORRECTED"} for r in signed),
                f"Image review pending for {ident}")
        require(all(r["human_decision"] != "CORRECTED" or r["exception"].strip() for r in signed),
                f"Missing correction details for {ident}")
        require(not seen.intersection(tokens), f"Reused evidence in {ident}")
        seen.update(tokens)
        times.append(measurements(row))
        configs.add(tuple(row[k] for k in SETUP))
    require(len(configs) <= 1, "Repeat sorties must have one approved configuration")
    return dict(status="RECORDS COMPLETE" if len(times) >= 3 and not pending else "HOLD",
                sorties=len(times), stations=3*len(times), pending=pending, seconds=round(math.fsum(times), 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    task = parser.add_mutually_exclusive_group(required=True)
    task.add_argument("--draft", type=Path, help="Prepare a new private CSV in the dossier directory")
    task.add_argument("--check", type=Path, help="Check the completed sortie CSV")
    args = parser.parse_args()
    try:
        if args.draft:
            print("Prepared", draft(args.draft))
        else:
            result = audit(args.check)
            print(result)
            return 0 if result["status"] == "RECORDS COMPLETE" else 1
    except (ValueError, TypeError, OSError, KeyError, OverflowError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
