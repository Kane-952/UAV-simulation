import sys
import unittest
from pathlib import Path
from tempfile import NamedTemporaryFile
from unittest.mock import Mock, patch

from bench.video import extract, validate_indices
from tests.test_bench import frame


class VideoTests(unittest.TestCase):
    def setUp(self):
        with NamedTemporaryFile(suffix=".mp4", delete=False) as sample:
            self.movie = Path(sample.name)
            self.addCleanup(self.movie.unlink)
            sample.write(b"mock recording")

    def test_exact_indices(self):
        cv = Mock()
        reader = cv.VideoCapture.return_value
        reader.get.return_value = 25
        reader.retrieve.side_effect = lambda: (True, reader.grab.call_count-1)
        cv.imencode.side_effect = lambda ext, i, options: (True, Mock(tobytes=Mock(return_value=frame(str(i)))))
        with patch.dict(sys.modules, {"cv2": cv}):
            meta, frames = extract(self.movie, [0, 21, 29])
        self.assertEqual(meta["indices"], [0, 21, 29])
        self.assertEqual(frames, [frame("0"), frame("21"), frame("29")])
        self.assertEqual(reader.grab.call_count, 30)
        reader.release.assert_called_once()

    def test_reject_nonlocal_and_bad_order(self):
        with self.assertRaisesRegex(ValueError, "local"):
            extract("rtsp://example.invalid/camera", [0, 2, 4])
        for bad in ([1, 3, 1], [-1, 2, 3], [0, 0, 1], [0, 1], [True, 3, 5]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_indices(bad)

    def test_end_of_stream(self):
        cv = Mock()
        reader = cv.VideoCapture.return_value
        reader.get.return_value = 30
        reader.grab.return_value = False
        with patch.dict(sys.modules, {"cv2": cv}):
            with self.assertRaisesRegex(ValueError, "Cannot read frame"):
                extract(self.movie, [0, 3, 5])
        reader.release.assert_called_once()
