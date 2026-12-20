import unittest
from bench.receipt import rows_for
from qualification.common import read_json, ROOT, MISSION
from qualification.vision import CONFIG, SAMPLES


class TransferTests(unittest.TestCase):
    def setUp(self):
        cfg = read_json(CONFIG)
        self.capture = dict(schema="rgb-bench/1", session="abc", source="files",
                            frames=[dict(station="P"+s, file="P"+s+".jpg", sha256=s*64) for s in "123"])
        self.report = dict(schema="bench-report/1", session="abc", source="files",
                           confidence=cfg["confidence_threshold"], model_sha256=cfg["weights_sha256"],
                           frames=[dict(**f, image_size={"width": 100, "height": 80}, detections=[])
                                   for f in self.capture["frames"]])
        self.box = dict(detection_id="P1:d001", bbox=[1, 2, 3, 4], confidence=.71, class_name="car", class_id=2)
        self.report["frames"][0]["detections"].append(self.box)

    def rows(self):
        return rows_for(self.capture, self.report, [(100, 80)]*3, "a"*64)

    def test_file_record(self):
        rows = self.rows()
        self.assertEqual([r["candidates"] for r in rows], [1, 0, 0])
        self.assertEqual([r["verdict"] for r in rows], ["FILE REPLAY"]*3)

    def test_no_automatic_physical_verdict(self):
        self.capture["source"] = self.report["source"] = "pi"
        self.assertTrue(all(row["verdict"] == "PENDING REVIEW" for row in self.rows()))

    def test_misjoined_report(self):
        self.report["session"] = "other"
        with self.assertRaisesRegex(ValueError, "different capture"):
            self.rows()

    def test_video_indices_and_source_must_match(self):
        self.report["source"] = self.capture["source"] = "video"
        rec = {"indices": [2, 4, 6], "sha256": "0" * 64, "fps_reported": 24}
        self.capture["recording"] = rec
        with self.assertRaisesRegex(ValueError, "different capture"):
            self.rows()
        self.report["recording"] = dict(rec, indices=[2, 4, 7])
        with self.assertRaisesRegex(ValueError, "different capture"):
            self.rows()
        self.report["recording"] = rec
        rows = self.rows()
        self.assertEqual([f["frame_index"] for f in rows], [2, 4, 6])
        self.assertTrue(all(f["verdict"] == "FILE REPLAY" for f in rows))

    def test_modified_model(self):
        self.report["model_sha256"] = "new"
        with self.assertRaisesRegex(ValueError, "model"):
            self.rows()

    def test_invalid_dimensions(self):
        self.report["frames"][0]["image_size"]["height"] = 81
        with self.assertRaisesRegex(ValueError, "dimensions"):
            self.rows()

    def test_duplicate_detection(self):
        self.report["frames"][0]["detections"].append(self.box)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.rows()

    def test_misplaced_candidate(self):
        self.box["bbox"][3] = 81
        with self.assertRaisesRegex(ValueError, "Invalid box"):
            self.rows()

    def test_smoke_record_matches_historical_inputs(self):
        smoke = read_json(ROOT / "evidence/bench_smoke.json")
        self.assertEqual(smoke["source"], "files")
        config = read_json(CONFIG)
        self.assertEqual(config["weights_sha256"], smoke["detector_sha256"])
        self.assertEqual(config["confidence_threshold"], smoke["confidence"])
        points = read_json(MISSION)["waypoints"]
        samples = {s["sample_id"]: s["sha256"] for s in read_json(SAMPLES)["samples"]}
        self.assertEqual(smoke["input_sha256"], [samples[p["sample_id"]] for p in points])
        trials = sorted((ROOT / "evidence/runs").glob("run_*_inspection"))
        self.assertEqual(len(trials), smoke["matching_missions"])
        for trial in trials:
            batches = [read_json(ROOT / "evidence/batches" / trial.name / (p["id"]+".json")) for p in points]
            self.assertEqual(smoke["input_sha256"], [b["results"][0]["image_sha256"] for b in batches])
            self.assertEqual(smoke["candidate_counts"], [b["detection_count"] for b in batches])
