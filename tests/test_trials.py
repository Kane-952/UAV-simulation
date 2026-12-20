"""Synthetic dossier tests. No flight or camera access."""
import csv
import json
import tempfile
import unittest
import uuid
from pathlib import Path

from bench.capture import capture, manifest_hash
from bench.receipt import rows_for
from qualification.common import ROOT, read_csv, read_json
from qualification.trials import audit, CHECKS, draft, KEYS, measurements
from qualification.vision import CONFIG
from tests.test_bench import frame


def save(path, rows, headers):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.gettempdir()) / ("trial-" + uuid.uuid4().hex)
        self.base.mkdir()
        self.addCleanup(self.cleanup)
        self.config = read_json(CONFIG)
        for n in range(3):
            self.make_sortie(n)
        self.csv = draft(self.base)
        self.rows = read_csv(self.csv)

    def cleanup(self):
        for p in self.base.iterdir():
            if p.is_dir():
                for f in p.iterdir():
                    f.unlink()
                p.rmdir()
            else:
                p.unlink()
        self.base.rmdir()

    def make_sortie(self, n):
        folder = self.base / f"sample-{n}"
        inputs = [self.base / f"fixture-{i}.jpg" for i in range(3)]
        for i, p in enumerate(inputs):
            p.write_bytes(frame(f"{i}-{n}"))
        info = capture(folder, "files", files=inputs)
        report = dict(schema="bench-report/1", session=info["session"], source="files",
                      confidence=self.config["confidence_threshold"],
                      model_sha256=self.config["weights_sha256"],
                      frames=[dict(**f, image_size={"width": 100, "height": 80}, detections=[])
                              for f in info["frames"]])
        (folder / "detections.json").write_text(json.dumps(report), "utf-8")
        (folder / "log.csv").write_text(f"fixture {n}", "utf-8")
        rows = rows_for(info, report, [(100, 80)]*3, manifest_hash(folder))
        for row in rows:
            row["human_decision"] = "CLEAR"
        header = (ROOT / "program/bench-form.csv").read_text("utf-8").strip().split(",")
        save(folder / "bench-record.csv", rows, header)

    def fill(self):
        for r in self.rows:
            for key in KEYS:
                if not r[key] and key not in ("recording_sha256", "issue_ref"):
                    r[key] = "test"
            r.update(dict.fromkeys(CHECKS, "YES"))
            r.update(date_local="2026-10-01", start_soc_pct="90", end_soc_pct="70",
                     reserve_floor_pct="50", takeoff_mass_g="1000", allowed_mass_g="1100",
                     flight_seconds="73.2", disposition="REVIEWED")

    def check(self):
        save(self.csv, self.rows, KEYS)
        return audit(self.csv)

    def test_pending_by_default_and_no_overwrite(self):
        self.assertEqual(audit(self.csv)["status"], "HOLD")
        with self.assertRaises(FileExistsError):
            draft(self.base)

    def test_three_complete(self):
        self.fill()
        self.assertEqual(self.check(), dict(status="RECORDS COMPLETE", sorties=3,
                                           stations=9, pending=[], seconds=219.6))

    def test_omitted_folder(self):
        self.rows.pop()
        with self.assertRaisesRegex(ValueError, "inventory"):
            self.check()

    def test_open_failure(self):
        self.fill()
        self.rows[2]["disposition"] = "HOLD"
        self.assertEqual(self.check()["status"], "HOLD")
        self.rows[2]["disposition"] = "SUPERSEDED"
        with self.assertRaisesRegex(ValueError, "superseded"):
            self.check()
        self.rows[2]["issue_ref"] = "test-issue"
        self.assertEqual(self.check()["sorties"], 2)

    def test_reuse_log(self):
        self.fill()
        row = self.rows[1]
        (self.base / row["log_ref"]).write_bytes((self.base / self.rows[0]["log_ref"]).read_bytes())
        row["log_sha256"] = self.rows[0]["log_sha256"]
        with self.assertRaisesRegex(ValueError, "Reused"):
            self.check()

    def test_changed_firmware(self):
        self.fill()
        self.rows[0]["firmware"] = "other"
        with self.assertRaisesRegex(ValueError, "configuration"):
            self.check()

    def test_report_modified(self):
        self.fill()
        path = self.base / self.rows[2]["report_ref"]
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "Changed evidence"):
            self.check()

    def test_incomplete_image_review(self):
        self.fill()
        path = self.base / self.rows[1]["run_id"] / "bench-record.csv"
        items = read_csv(path)
        items[0]["human_decision"] = "PENDING"
        save(path, items, list(items[0]))
        with self.assertRaisesRegex(ValueError, "pending"):
            self.check()

    def test_recorded_limits(self):
        self.fill()
        for key, value in (("takeoff_mass_g", "1101"), ("reserve_floor_pct", "71"),
                           ("weather_checked", "NO"), ("flight_seconds", "NaN"),
                           ("log_ref", ""), ("allowed_mass_g", "inf")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                measurements(dict(self.rows[0], **{key: value}))
