"""Explicit local capture and inspection commands. A file import never opens a camera."""
import argparse
import subprocess
from pathlib import Path

from .capture import SOURCES, capture, manifest_hash, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    take = modes.add_parser("capture", help="Create a new three-image session")
    take.add_argument("--source", choices=SOURCES, required=True)
    take.add_argument("--out", type=Path, required=True)
    take.add_argument("--files", nargs=3, type=Path)
    take.add_argument("--video", type=Path, help="Local recording")
    take.add_argument("--indices", nargs=3, type=int, help="Three increasing frame numbers, first frame is 0")
    take.add_argument("--device", type=int, default=0)
    audit = modes.add_parser("verify", help="Check a session after copying it")
    audit.add_argument("folder", type=Path)
    audit.add_argument("--decode", action="store_true", help="Also decode JPEGs using Pillow")
    audit.add_argument("--expect", help="SHA-256 printed on the capture computer")
    receipt = modes.add_parser("receipt", help="Verify copied frames against the source and prepare a record")
    receipt.add_argument("folder", type=Path)
    receipt.add_argument("--expect", required=True, help="SHA-256 printed on the capture computer")
    infer = modes.add_parser("infer", help="Check frames and use the CPU model on this computer")
    infer.add_argument("folder", type=Path)
    infer.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.mode == "capture":
            data = capture(args.out, args.source, files=args.files, device=args.device,
                           video=args.video, indices=args.indices)
        elif args.mode == "verify":
            data = verify(args.folder, decode=args.decode, expected=args.expect)
        elif args.mode == "receipt":
            from .receipt import create
            data = create(args.folder, args.expect)
            print("Record for review:", args.folder / "bench-record.csv")
        else:
            from .report import make_report
            data = make_report(args.folder, args.model)
            print("Vehicle candidates:", [len(f["detections"]) for f in data["frames"]])
            print("Open", args.folder / "inspection.html")
        print("PASS", data["source"], data["session"], len(data["frames"]), "frames")
        print("Manifest SHA-256", manifest_hash(args.out if args.mode == "capture" else args.folder))
    except (ValueError, OSError, KeyError, TypeError, ImportError, RuntimeError, EOFError,
            subprocess.SubprocessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
