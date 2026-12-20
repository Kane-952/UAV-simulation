"""Generate deterministic results from read-only evidence. Never rewrite the baseline."""
import hashlib
import json
from datetime import date

from simulation.px4_sitl.verify_px4_run import verify_run

from .common import ROOT, MISSION, DESIGN, read_json, read_csv, csv_bytes, require
from .change import compare_with_review
from .crosscheck import crosscheck
from .design import review
from .planning import PROGRAM, schedule, duration
from .quotes import TEMPLATE, evaluate
from .scenarios import exercise
from .vision import compare
from . import platforms, stations

MANIFEST = ROOT / "evidence/manifest.json"
RUNS = ROOT / "evidence/runs"


def hashes():
    paths = [p for p in (ROOT / "evidence").rglob("*") if p.is_file() and p != MANIFEST]
    paths += [DESIGN, MISSION, ROOT / "configs/vision.json", ROOT / "safety/state_machine.py",
              ROOT / "simulation/mission_command_adapter.py", ROOT / "simulation/px4_sitl/verify_px4_run.py",
              ROOT / "qualification/rule_cases.py", ROOT / "qualification/adapter_cases.py"]
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(paths)}


def check_inputs():
    current, frozen = hashes(), read_json(MANIFEST)
    changed = sorted(k for k in current.keys() | frozen.keys() if current.get(k) != frozen.get(k))
    require(not changed, "Frozen inputs changed: " + ", ".join(changed))
    return len(current)


def replay(traces):
    attempts = read_json(ROOT / "evidence/attempts.json")
    require(len(attempts) == 9 and sum(r["status"] == "FAIL" for r in attempts) == 3,
            "Attempt history changed")
    accepted = {r["run_id"]: r for r in attempts if r["scenario"] != "smoke" and r["status"] == "PASS"}
    require(set(accepted) == {r["run_id"] for r in traces}, "Accepted cohort mismatch")
    missions, checks = [], []
    for trace in traces:
        run = trace["run_id"]
        reference = accepted[run]
        result = verify_run(RUNS / run, MISSION)
        n = 24 if trace["scenario"] == "inspection" else 28
        require(result["status"] == "PASS" and result["check_count"] == n == result["passed_count"]
                and all(c["passed"] for c in result["checks"]), f"Check failure in {run}")
        for key in ("run_id", "scenario", "sample_count", "event_count", "passed_count", "check_count"):
            require(result[key] == reference[key], f"Archived {key} mismatch: {run}")
        require(abs(reference["duration_s"] - result["duration_s"]) < 0.001
                and result["sample_count"] == trace["samples"] and result["event_count"] == trace["events"],
                f"Timing or data mismatch: {run}")
        missions.append(dict(run_id=run, scenario=trace["scenario"], duration_s=round(result["duration_s"], 3),
                             samples=trace["samples"], events=trace["events"],
                             passed=n, checks=n, status=result["status"]))
        checks.extend(dict(run_id=run, check=c["check"], status="PASS" if c["passed"] else "FAIL")
                      for c in result["checks"])
    require(len(checks) == 128, "Expected 128 flight checks")
    return missions, checks


def qualification_rows(traces, bom, options, vision, n_inputs):
    pod, = [r for r in bom if r["id"] == "payload"]
    primary, = [row for row in options if row["result"] == "PASS"]
    require(pod["line_g"] <= read_json(DESIGN)["maximum_payload_mass"]["value"], "Payload too heavy")
    require(vision[2]["tp"] == 12 and vision[2]["fp"] == 7 and vision[2]["fn"] == 6
            and vision[2]["ap50_all_candidates"] == 0.71398483, "Changed vision baseline")
    require(all(r["state"] == "NO QUOTE" for r in evaluate(TEMPLATE, date(2026, 12, 19))),
            "Keep supplier responses under local/ and the public template empty")
    details = [
        f"{pod['line_g']:.2f} g pod and {primary['total_g']:.2f} g aircraft",
        f"{primary['sizing_min']:.2f} min and {primary['thrust_ratio']:.3f} at sizing mass",
        f"12 TP / 7 FP / 6 FN and AP50 {vision[2]['ap50_all_candidates']:.2%}",
        "30 policy cases + 12 adapter cases / 75 steps",
        "WP1 exception reproduced and nine receipts joined",
        "3 runs at 24/24",
        "2 runs at 28/28",
        f"11 holds and max final offset {max(t['final_distance_m'] for t in traces):.3f} m",
        f"{n_inputs} frozen inputs and deterministic reports",
        "Human review record pending",
        "No domestic quotation on file",
        "Separate holdout and decision pending",
        "Physical work deferred",
        "File handoff and mocked device paths exercised",
        "Physical camera acquisition pending",
        "B01-R1 mesh and 12-hole pattern verified",
    ]
    dates = (["2026-10-04"] * 4 + ["2026-12-19"] + ["2026-10-05"] * 2
             + ["2026-12-19"] * 2 + [""] * 4 + ["2026-12-19", "", "2026-12-19"])
    states = ["PASS"] * 9 + ["PENDING", "HOLD", "PENDING", "DEFERRED", "PASS", "DEFERRED", "PASS"]
    requirements = {row["id"]: row for row in read_csv(PROGRAM / "requirements.csv")}
    require(len(requirements) == 16, "Trace matrix incomplete")
    return [{**requirements[f"Q{i:02}"], "status": state, "result": detail, "record_date": recorded}
            for i, (state, detail, recorded) in enumerate(zip(states, details, dates, strict=True), 1)]


def generate():
    count = check_inputs()
    traces = crosscheck()
    missions, checks = replay(traces)
    cases = exercise()
    vision = compare()
    bom, options, stress, params = review()
    matrix = qualification_rows(traces, bom, options, vision, count)
    work = read_csv(PROGRAM / "work.csv")
    plans = {"one_reviewer": schedule(work), "two_reviewers": schedule(work, qa_slots=2),
             "sample_delay": schedule(work, delay={"W02": 2})}
    summary = dict(inputs=count, runs=len(missions), checks=len(checks), policy_cases=len(cases),
                   steps=sum(t["steps"] for t in cases), design=params,
                   review_day={k: duration(v) for k, v in plans.items()})
    tables = dict(missions=missions, checks=checks, scenarios=cases, crosscheck=traces,
                  bom=bom, batteries=options, stress=stress, thresholds=vision, qualification=matrix,
                  change_impact=compare_with_review(), platforms=platforms.references(platforms.load()),
                  waypoints=stations.compare(),
                  schedule=[dict(plan=k, **row) for k, rows in plans.items() for row in rows])
    output = {name + ".csv": csv_bytes(rows) for name, rows in tables.items()}
    output["summary.json"] = (json.dumps(summary, indent=2) + "\n").encode()
    return output


def sync(files, refresh=False):
    for name, content in files.items():
        path = ROOT / "reports" / name
        if refresh:
            path.write_bytes(content)
        require(path.is_file() and path.read_bytes() == content, f"Report drift: {name}")
