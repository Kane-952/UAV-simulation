"""Simulate the proposed review schedule in working days. No calendar is booked."""
import argparse
from collections import Counter
from datetime import date

from .common import ROOT, read_csv, require
from .design import indexed

PROGRAM = ROOT / "program"


def schedule(tasks, qa_slots=1, delay=None):
    """Finish-to-start scheduling, no preemption. CSV order breaks ties within each role."""
    require(type(qa_slots) is int and qa_slots > 0, "Invalid reviewer capacity")
    items = indexed(tasks)
    require(items, "Empty work plan")
    delay = delay or {}
    require(set(delay) <= items.keys(), "Unknown task")
    require(all(type(n) is int and n >= 0 for n in delay.values()), "Negative or invalid delay")
    predecessors = {k: set(v["after"].split()) for k, v in items.items()}
    require(all(p <= items.keys() for p in predecessors.values()), "Missing predecessor")
    require(all(v["role"].strip() and int(v["days"]) > 0 for v in tasks), "Invalid role or duration")
    assigned = {}
    day = 1
    while len(assigned) < len(items):
        busy = Counter(x["role"] for x in assigned.values() if x["finish"] >= day)
        for key, task in items.items():
            if key in assigned or not predecessors[key] <= assigned.keys():
                continue
            ready = 1 + max((assigned[k]["finish"] for k in predecessors[key]), default=0)
            role = task["role"]
            if ready > day or busy[role] >= (qa_slots if role == "QA" else 1):
                continue
            duration = int(task["days"]) + delay.get(key, 0)
            assigned[key] = dict(id=key, task=task["task"], role=role, ready=ready,
                                 start=day, finish=day + duration - 1,
                                 queue_days=day-ready, after=task["after"])
            busy[role] += 1
        if len(assigned) < len(items):
            ends = [v["finish"] for v in assigned.values() if v["finish"] >= day]
            require(ends, "Dependency cycle")
            day = min(ends) + 1
    return [assigned[k] for k in items]


def duration(plan):
    return max(t["finish"] for t in plan)


def registers():
    names = ("requirements", "interfaces", "issues", "risks", "actions", "decisions", "work")
    records = {name: read_csv(PROGRAM / (name + ".csv")) for name in names}
    ids = {name: set(indexed(rows)) for name, rows in records.items()}
    known = set.union(*ids.values())
    require(len(known) == sum(map(len, ids.values())), "IDs must be unique")
    require(ids["requirements"] == {f"Q{n:02}" for n in range(1, 17)}, "Requirement coverage")
    for row in records["actions"]:
        require(row["status"] in {"Planned", "Waiting", "Done", "Deferred", "Active"}, "Action status")
    for table, rows in records.items():
        for row in rows:
            for key, value in row.items():
                if key not in ("closed", "after"):
                    require(value.strip(), f"{row['id']} is missing {key}")
            if table == "interfaces":
                require(row["verification"] in ids["requirements"], "Interface trace")
            if table == "risks":
                require(row["linked"] in ids["issues"] | ids["actions"], "Risk trace")
            if table == "issues":
                require(row["status"] in ("Closed", "Monitor", "Open"), "Issue status")
                require((row["status"] == "Closed") == bool(row["closed"]), "Closure record")
                start = date.fromisoformat(row["opened"])
                require(not row["closed"] or date.fromisoformat(row["closed"]) >= start,
                        "Closure cannot precede opening")
            for field in ("link", "source", "evidence"):
                if field in row and row[field] not in known:
                    target = (ROOT / row[field]).resolve()
                    require(ROOT.resolve() in target.parents and target.is_file(),
                            f"{row['id']} missing {row[field]}")
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qa", default=1, type=int, help="Available QA reviewers")
    parser.add_argument("--delay", nargs=2, metavar=("TASK", "EXTRA_DAYS"))
    args = parser.parse_args()
    try:
        delay = {args.delay[0]: int(args.delay[1])} if args.delay else {}
        rows = schedule(read_csv(PROGRAM / "work.csv"), args.qa, delay)
    except ValueError as error:
        parser.error(str(error))
    for row in rows:
        print("{id}  D{start:02}-D{finish:02}  {role:12}  {task}  (queue {queue_days}d)".format(**row))
    print(f"Decision on working day {duration(rows)}")


if __name__ == "__main__":
    main()
