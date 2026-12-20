"""Build the local project view and GitHub figures from the same verified tables."""
import csv
import io
import json
from html import escape

from .common import ROOT, read_csv, read_json
from .planning import PROGRAM

COLORS = {"Program": "#294462", "Data": "#116f89", "Software": "#4064a5", "QA": "#a55312",
          "Vision": "#675798", "Integration": "#087765"}


def svg(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img"><title>{escape(title)}</title>'
            f'<rect width="{width}" height="{height}" fill="#f5f8fa" rx="16"/>'
            '<g font-family="Arial, sans-serif" fill="#18354d">' + "".join(body) + '</g></svg>\n').encode()


def label(x, y, text, size=15, **attrs):
    options = " ".join(f'{key.replace("_","-")}="{value}"' for key, value in attrs.items())
    return f'<text x="{x}" y="{y}" font-size="{size}" {options}>{escape(str(text))}</text>'


def schedule_svg(plan):
    rows = [t for t in plan if t["plan"] == "one_reviewer"]
    days = max(int(t["finish"]) for t in rows)
    width = 580 / days
    parts = [label(32, 40, "Threshold change review", 24, font_weight=700),
             label(32, 68, "One QA reviewer. Work starts after scope approval.", 16, fill="#506579")]
    for n in range(days):
        x = 458 + n * width
        parts += [label(round(x + width/2, 2), 103, "D" + str(n+1), 14, text_anchor="middle"),
                  f'<path d="M{x:.2f} 112v324" stroke="#d8e1e8"/>']
    for i, row in enumerate(rows):
        y = 118 + i*36
        start = int(row["start"])
        queue = int(row["queue_days"])
        x = 458 + (start-1)*width
        w = (int(row["finish"])-start+1)*width
        parts += [label(32, y+18, row["id"], 14, fill="#587087"),
                  label(85, y+18, row["task"], 15),
                  label(349, y+18, row["role"], 14, fill=COLORS[row["role"]]),
                  f'<rect x="{x+4:.2f}" y="{y}" rx="5" width="{w-8:.2f}" height="25" '
                  f'fill="{COLORS[row["role"]]}"/>']
        if queue:
            parts += [f'<rect x="{x-queue*width+4:.2f}" y="{y}" width="{queue*width-8:.2f}" '
                      'height="25" rx="4" fill="#ffead1"/>',
                      label(round(x-queue*width/2, 2), y+18, "QA queue", 13,
                            text_anchor="middle", fill="#91460a")]
    parts.append(label(32, 469, "With two QA reviewers, W05 and W06 can run in parallel.", 16))
    return svg(1070, 495, "Proposed CR-01 Gantt schedule", parts)


def flights():
    labels = {"INSPECTION_TRIGGER": "拍摄触发", "AI_INSPECTION_COMPLETED": "推理完成",
              "WAYPOINT_REACHED": "抵达航点", "SAFETY_INPUT_INJECTED": "注入异常",
              "SAFETY_RTL_COMMAND_REQUESTED": "请求返航", "RTL_COMMAND_REQUESTED": "请求返航",
              "SAFETY_PX4_RTL_OBSERVED": "进入返航", "PX4_RTL_OBSERVED": "进入返航",
              "LAND_OBSERVED": "已着陆", "DISARM_OBSERVED": "解除武装",
              "TAKEOFF_COMMAND_SUCCEEDED": "起飞指令已确认"}
    output = []
    for folder in sorted((ROOT / "evidence/runs").glob("run_*")):
        points, actions = [], []
        for row in read_csv(folder / "telemetry.csv"):
            keys = ("elapsed_s", "east_m", "north_m", "relative_altitude_m")
            if all(row[key] for key in keys) and row["origin_frozen"] == "True":
                points.append([round(float(row[key]), 3) for key in keys] + [row["flight_mode"]])
        for row in read_csv(folder / "events.csv"):
            if row["event"] in labels:
                wp = json.loads(row["payload_json"]).get("waypoint_id", "")
                actions.append([round(float(row["elapsed_s"]), 3), labels[row["event"]], wp])
        output.append(dict(id=folder.name, points=points, events=actions))
    return output


def flight_svg(tracks):
    elements = [label(32, 40, "Inspection and return to launch", 24, font_weight=700),
                label(32, 69, "PX4 SITL    /    gz_x500    /    default", 15, fill="#516879"),
                label(32, 115, "Ground track   (m)", 16, font_weight=700),
                label(380, 115, "Relative altitude   (m)", 16, font_weight=700)]
    for alt in (0, 8, 20, 30):
        y = 378-alt*7
        elements += [f'<path d="M392 {y}h642" stroke="#d1dfe8"/>',
                     label(378, y+5, alt, 14, text_anchor="end")]
    for sec in range(0, 101, 20):
        elements.append(label(392+sec*5.8, 405, str(sec)+"s", 14, text_anchor="middle"))
    for n in range(0, 16, 5):
        elements.append(f'<path d="M{65+n*14} 160v210M65 {370-n*14}h210" stroke="#d1dfe8"/>')
    for i, (idx, color, title, x) in enumerate([(0, "#185dae", "Inspection 1", 592),
                                               (3, "#b35414", "AI failure", 768),
                                               (4, "#007461", "Low energy", 905)]):
        dash = ' stroke-dasharray="7 5"' if i == 2 else ""
        elements += [f'<path d="M{x} 109h25" stroke="{color}" stroke-width="4"{dash}/>',
                     label(x+33, 114, title, 14, fill=color)]
        rows = tracks[idx]["points"]
        for coords in ([(65+e*14, 370-n*14) for t, e, n, z, mode in rows],
                       [(392+t*5.8, 378-z*7) for t, e, n, z, mode in rows]):
            points = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
            elements.append(f'<polyline points="{points}" stroke="{color}" stroke-width="3" '
                            f'fill="none" stroke-linejoin="round"{dash}/>')
    for x, y, dx, dy, title in [(65,370,10,-11,"Home"),(65,160,10,23,"WP1"),
                                (275,160,-47,23,"WP2"),(275,370,-47,-11,"WP3")]:
        elements += [f'<circle cx="{x}" cy="{y}" r="6" fill="#1b3347" stroke="white"/>',
                     label(x+dx, y+dy, title, 14, font_weight=700)]
    elements.append(label(32, 445, "Both injected faults ended the inspection after WP1. All five missions landed and disarmed near Home.", 16))
    return svg(1070, 470, "PX4 inspection and fault returns", elements)


def publish(files, refresh=False):
    def table(name):
        return list(csv.DictReader(io.StringIO(files[name+".csv"].decode())))
    data = {name: table(name) for name in ("missions", "crosscheck", "qualification", "schedule",
                                           "batteries", "thresholds", "change_impact", "platforms", "waypoints")}
    data.update({name: read_csv(PROGRAM / (name+".csv")) for name in ("issues", "risks", "actions")})
    data["parts"] = read_csv(ROOT / "sourcing/aircraft.csv")
    data["gates"] = read_csv(PROGRAM / "flight-plan.csv")
    data["flights"] = flights()
    data["milestones"] = read_json(ROOT / "evidence/milestones.json")
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    outputs = {"data.js": ("window.PROJECT = "+raw+";\n").encode(),
               "assets/schedule.svg": schedule_svg(data["schedule"]),
               "assets/flight.svg": flight_svg(data["flights"])}
    for name, content in outputs.items():
        p = ROOT / "docs" / name
        if refresh:
            p.write_bytes(content)
        if not p.is_file() or p.read_bytes() != content:
            raise ValueError("Stale project view: " + name)
