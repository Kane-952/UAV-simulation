"""Extract exact zero-based frame indices from a local recording. No stream URLs."""
import hashlib
import math
from pathlib import Path

from .capture import check


def validate_indices(indices):
    check(isinstance(indices, (tuple, list)) and len(indices) == 3
          and all(type(i) is int and i >= 0 for i in indices)
          and indices[0] < indices[1] < indices[2],
          "Use three strictly increasing, nonnegative frame numbers")


def extract(path, indices):
    validate_indices(indices)
    path = Path(path)
    check(path.suffix.lower() in {".mp4", ".mov", ".avi", ".mkv"} and path.is_file(),
          "Provide a local MP4, MOV, AVI or MKV")
    import cv2

    start = path.stat()
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024**2), b""):
            digest.update(chunk)
    video = cv2.VideoCapture(str(path.resolve()))
    try:
        check(video.isOpened(), "Cannot open recording. Check the local codec.")
        fps = float(video.get(cv2.CAP_PROP_FPS))
        meta = {"sha256": digest.hexdigest(), "indices": list(indices),
                "fps_reported": round(fps, 6) if math.isfinite(fps) and fps > 0 else None}
        frames = []
        for i in range(indices[-1]+1):
            check(video.grab(), f"Cannot read frame {i}. Check indices and codec.")
            if i not in indices:
                continue
            ok, frame = video.retrieve()
            check(ok and frame is not None, f"Cannot decode frame {i}")
            ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 96])
            check(ok, "Cannot encode selected frame")
            frames.append(jpeg.tobytes())
        finish = path.stat()
        check((start.st_size, start.st_mtime_ns) == (finish.st_size, finish.st_mtime_ns),
              "Recording changed during extraction")
        return meta, frames
    finally:
        video.release()
