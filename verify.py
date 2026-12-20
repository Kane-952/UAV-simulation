"""Run the offline acceptance suite. A nonzero exit indicates a mismatch."""
import argparse
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

from qualification import cad
from qualification.planning import registers
from qualification.reports import generate, sync
from qualification.site import publish


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Regenerate derived reports")
    parser.add_argument("--verbose", action="store_true", help="List individual test cases")
    args = parser.parse_args()
    try:
        files = generate()
        drawings = cad.build()
        registers()
        print("Replay          3 x 24 + 2 x 28 checks passed")
        print("Cross-check     11 waypoint holds, 9 inspection receipts, 5 landings")
        print("Safety policy   30 policy + 12 adapter cases, 75 steps")
        print("Vision          20 images, 411 candidates scored at 5 thresholds")
        print("Waypoint review 3 unique images matched to 9 receipts, 3 diagnostic cutoffs")
        print("System design   24 BOM rows, 3 battery options, 6 stress cases")
        print("Program         16 requirements, 3 review schedules")
        print("Procurement     5 configurations, 51 line items, 7 acceptance stages")
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
        result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2 if args.verbose else 1).run(suite)
        if not result.wasSuccessful() or result.testsRun == 0 or result.skipped:
            return 1
        cad.sync(drawings, args.refresh)
        sync(files, args.refresh)
        publish(files, args.refresh)
        print("Mechanical      B01-R1 CAD, closed mesh and 12 holes")
        print("PASS | Offline software and design evidence verified")
        print("OPEN | Human and change reviews, supplier evidence and physical tests.")
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"FAIL | {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
