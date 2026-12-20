"""Capture three operator-triggered stills, or import an existing three-image set."""
import json
import shutil
import subprocess
import time
import uuid
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

STATIONS = ("P1", "P2", "P3")
FORMAT = "rgb-bench/1"
SOURCES = ("usb", "pi", "files", "video")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def inspect_jpeg(path):
    check(path.is_file() and not path.is_symlink(), f"Missing or linked file: {path.name}")
    check(4 < path.stat().st_size <= 32 * 1024**2, f"Invalid file length: {path.name}")
    raw = path.read_bytes()
    check(raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9"),
          f"Not a complete JPEG: {path.name}")
    return sha256(raw).hexdigest()


def pi_still(path):
    subprocess.run(["rpicam-still", "--nopreview", "--timeout", "2000",
                    "--width", "1280", "--height", "720", "--encoding", "jpg",
                    "--output", str(path)], check=True, timeout=20)


def usb_still(path, device):
    import cv2

    camera = cv2.VideoCapture(device)
    try:
        check(camera.isOpened(), f"Cannot open USB camera index {device}")
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        for _ in range(6):
            ok, frame = camera.read()
            check(ok and frame is not None, "No camera frame")
        ok, encoded = cv2.imencode(".jpg", frame)
        check(ok, "JPEG encoding failed")
        path.write_bytes(encoded.tobytes())
    finally:
        camera.release()


def capture(folder, source, *, files=None, device=0, prompt=input, video=None, indices=None):
    check(source in SOURCES, "Unknown input type")
    check((source == "files" and files and len(files) == 3)
          or (source != "files" and files is None), "Use exactly three paths with --source files")
    check(device >= 0, "Negative device index")
    check((source == "video" and video and indices)
          or (source != "video" and video is None and indices is None),
          "Use --video and --indices only with --source video")
    if source == "pi":
        check(shutil.which("rpicam-still"), "Install rpicam-apps and check CSI camera detection")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False)
    if source == "video":
        from .video import extract
        recording, frames = extract(video, indices)
    session = uuid.uuid4().hex
    # On Windows, monotonic() can tick every 15.6 ms, slower than local image imports.
    start = time.perf_counter_ns()
    records = []
    for i, station in enumerate(STATIONS):
        target = folder / f"{station}.jpg"
        if source == "files":
            shutil.copyfile(files[i], target)
        elif source == "video":
            target.write_bytes(frames[i])
        else:
            prompt(f"{station}: set the scene, then press Enter to capture. Ctrl+C stops. ")
            if source == "pi":
                pi_still(target)
            else:
                usb_still(target, device)
        digest = inspect_jpeg(target)
        check(digest not in {r["sha256"] for r in records}, "Duplicate frame. Change the scene.")
        records.append(dict(station=station, file=target.name, sha256=digest,
                            elapsed_ns=time.perf_counter_ns()-start,
                            saved_utc=datetime.now(timezone.utc).isoformat()))
    info = dict(schema=FORMAT, source=source, session=session, frames=records)
    if source == "video":
        info["recording"] = recording
    tmp = folder / "manifest.part"
    tmp.write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    verified = verify(folder, manifest=tmp.name)
    tmp.replace(folder / "manifest.json")
    return verified


def manifest_hash(folder):
    return sha256((Path(folder) / "manifest.json").read_bytes()).hexdigest()


def verify(folder, *, decode=False, manifest="manifest.json", expected=None):
    folder = Path(folder)
    path = folder / manifest
    check(not path.is_symlink() and path.is_file(), "Missing or linked capture manifest")
    raw = path.read_bytes()
    if expected is not None:
        check(sha256(raw).hexdigest() == expected, "Manifest differs from the original capture")
    doc = json.loads(raw.decode("utf-8"))
    check(isinstance(doc, dict) and doc.get("schema") == FORMAT
          and doc.get("source") in SOURCES, "Unknown capture format")
    if doc["source"] == "video":
        from .video import validate_indices
        recording = doc.get("recording")
        check(isinstance(recording, dict), "Missing recording source")
        validate_indices(recording.get("indices"))
        file_id = recording.get("sha256")
        check(isinstance(file_id, str) and len(file_id) == 64
              and all(c in "0123456789abcdef" for c in file_id), "Recording hash")
    else:
        check("recording" not in doc, "Unexpected recording metadata")
    session = doc.get("session")
    check(isinstance(session, str) and uuid.UUID(hex=session).hex == session, "Invalid session")
    frames = doc.get("frames")
    check(isinstance(frames, list) and len(frames) == 3, "Three frames required")
    seen = set()
    previous = -1
    for station, frame in zip(STATIONS, frames, strict=True):
        check(isinstance(frame, dict) and frame.get("station") == station
              and frame.get("file") == f"{station}.jpg", "Station or filename mismatch")
        elapsed = frame.get("elapsed_ns")
        check(type(elapsed) is int and elapsed > previous, "Non-increasing capture times")
        check(datetime.fromisoformat(frame["saved_utc"]).tzinfo == timezone.utc,
              "Expected UTC timestamp")
        previous = elapsed
        path = folder / frame["file"]
        digest = inspect_jpeg(path)
        check(digest == frame["sha256"] and digest not in seen, f"Changed or duplicate: {path.name}")
        seen.add(digest)
        if decode:
            from PIL import Image
            with Image.open(path) as im:
                check(im.format == "JPEG" and im.width * im.height <= 52000000, "Image type or size")
                im.load()
    return doc
