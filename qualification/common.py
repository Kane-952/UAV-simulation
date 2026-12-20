"""Shared paths and data readers. Neither network nor simulator access is required."""
import csv
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "configs/design_config.yaml"
MISSION = ROOT / "simulation/px4_sitl/mission_config.yaml"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        require(len(set(reader.fieldnames or [])) == len(reader.fieldnames or []),
                f"Duplicate column in {path.name}")
        require(rows and all(None not in row and None not in row.values() for row in rows),
                f"Empty or malformed CSV: {path.name}")
        return rows


def csv_bytes(rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")
