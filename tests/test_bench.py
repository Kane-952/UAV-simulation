"""Exercise camera control flow without accessing a physical camera."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid
from unittest.mock import Mock, patch

from bench.capture import capture, manifest_hash, verify


def frame(marker):
    # A transport fixture with JPEG boundaries. Pixel decoding uses actual images separately.
    return b"\xff\xd8\xff" + marker.encode() + b"\xff\xd9"


class BenchTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.gettempdir()) / ("rgb-bench-" + uuid.uuid4().hex)
        self.base.mkdir()
        self.out = self.base / "session"
        self.files = [self.base / f"{i}.jpg" for i in range(3)]
        for path in self.files:
            path.write_bytes(frame(path.stem))

    def tearDown(self):
        if self.out.is_dir():
            for file in self.out.iterdir():
                file.unlink()
            self.out.rmdir()
        for file in self.files:
            file.unlink()
        self.base.rmdir()

    def import_files(self):
        return capture(self.out, "files", files=self.files)

    def test_import_and_no_overwrite(self):
        self.assertEqual(self.import_files(), verify(self.out))
        with self.assertRaises(FileExistsError):
            self.import_files()

    def test_source_hash_detects_manifest_substitution(self):
        data = self.import_files()
        digest = manifest_hash(self.out)
        verify(self.out, expected=digest)
        data["session"] = uuid.uuid4().hex
        (self.out / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "original capture"):
            verify(self.out, expected=digest)

    def test_reject_non_utc_record(self):
        data = self.import_files()
        data["frames"][0]["saved_utc"] = "2026-12-19T10:00:00+02:00"
        (self.out / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "UTC"):
            verify(self.out)

    def test_duplicate_fails_before_commit(self):
        self.files[1].write_bytes(self.files[0].read_bytes())
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.import_files()
        self.assertFalse((self.out / "manifest.json").exists())

    def test_corrupted_transfer(self):
        self.import_files()
        (self.out / "P2.jpg").write_bytes(frame("other"))
        with self.assertRaisesRegex(ValueError, "Changed"):
            verify(self.out)

    def test_truncation(self):
        self.files[1].write_bytes(frame("test")[:-1])
        with self.assertRaisesRegex(ValueError, "complete JPEG"):
            self.import_files()

    def test_station_mismatch(self):
        data = self.import_files()
        data["frames"][0]["file"] = "P2.jpg"
        (self.out / "manifest.json").write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Station"):
            verify(self.out)

    def test_missing_transfer(self):
        self.import_files()
        (self.out / "P1.jpg").unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            verify(self.out)

    def test_clock_regression(self):
        with patch("bench.capture.time.perf_counter_ns", side_effect=[0, 10, 20, 15]):
            with self.assertRaisesRegex(ValueError, "Non-increasing"):
                self.import_files()
        self.assertFalse((self.out / "manifest.json").exists())

    def test_usb_read_failure_releases_device(self):
        cv = Mock()
        cam = cv.VideoCapture.return_value
        cam.read.return_value = (False, None)
        with patch.dict(sys.modules, {"cv2": cv}):
            with self.assertRaisesRegex(ValueError, "No camera frame"):
                capture(self.out, "usb", device=3, prompt=Mock())
        cv.VideoCapture.assert_called_once_with(3)
        cam.release.assert_called_once()
        self.assertFalse((self.out / "manifest.json").exists())

    def test_usb_unavailable(self):
        cv = Mock()
        cv.VideoCapture.return_value.isOpened.return_value = False
        with patch.dict(sys.modules, {"cv2": cv}):
            with self.assertRaisesRegex(ValueError, "Cannot open"):
                capture(self.out, "usb", prompt=Mock())
        cv.VideoCapture.return_value.release.assert_called_once()

    def test_usb_three_positions(self):
        cv = Mock()
        cv.VideoCapture.return_value.read.return_value = (True, object())
        cv.imencode.side_effect = [(True, Mock(tobytes=Mock(return_value=frame(n)))) for n in "abc"]
        with patch.dict(sys.modules, {"cv2": cv}):
            data = capture(self.out, "usb", prompt=Mock())
        self.assertEqual(cv.VideoCapture.return_value.release.call_count, 3)
        self.assertEqual(data["source"], "usb")

    def test_pi_missing_utility(self):
        with patch("bench.capture.shutil.which", return_value=None):
            with self.assertRaisesRegex(ValueError, "rpicam-apps"):
                capture(self.out, "pi", prompt=Mock())
        self.assertFalse(self.out.exists())

    def test_pi_capture_invocation(self):
        def produce(args, check, timeout):
            self.assertEqual(args[0], "rpicam-still")
            self.assertTrue(check)
            self.assertEqual(timeout, 20)
            dest = Path(args[args.index("--output")+1])
            dest.write_bytes(frame(dest.stem))
        with patch("bench.capture.shutil.which", return_value="rpicam-still"), \
                patch("bench.capture.subprocess.run", side_effect=produce):
            self.assertEqual(capture(self.out, "pi", prompt=Mock())["source"], "pi")

    def test_pi_timeout(self):
        with patch("bench.capture.shutil.which", return_value="rpicam-still"), \
                patch("bench.capture.subprocess.run", side_effect=subprocess.TimeoutExpired("pi", 20)):
            with self.assertRaises(subprocess.TimeoutExpired):
                capture(self.out, "pi", prompt=Mock())
        self.assertFalse((self.out / "manifest.json").exists())
