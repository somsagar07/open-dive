"""Validate measured traces and combine per-suite or per-model runs for publication."""

import argparse
import csv
import json
import math
from pathlib import Path

from opendive import benchmark, projects, report, screen_runs

ROOT = Path(__file__).resolve().parent


def review(row, frames=None, *, seed=0):
    """Recompute every grade from the actions. Optionally capture replay images."""
    if row["suite"] == "projects":
        scenario = projects.project(row["index"], seed)
        cuts = row["turn_ends"]
        if (
            len(cuts) != len(row["checks"])
            or not cuts
            or cuts[-1] != len(row["actions"])
        ):
            raise ValueError("Project step counts disagree.")
        plans = []
        start = 0
        for end in cuts:
            if type(end) is not int or end < start:
                raise ValueError("Bad project step boundary.")
            plans.append(row["actions"][start:end] or None)
            start = end
        expected = projects.replay(scenario, plans)
    elif row["suite"] == "screen-runs":
        expected = screen_runs.replay(
            row["index"],
            row["actions"],
            seed=seed,
            invalid=row.get("failure") == "Invalid response",
            frames=frames,
        )
    else:
        raise ValueError("Unknown endurance suite.")
    for key in (
        "index",
        "suite",
        "title",
        "task",
        "group",
        "total",
        "prefix",
        "correct",
        "passed",
        "failure",
        "sections",
        "limit",
    ):
        if row.get(key) != expected.get(key):
            raise ValueError(f"Recorded {key} disagrees with replay on {row['title']}.")

    def grade(items):
        return [
            {k: v for k, v in item.items() if k not in {"reply", "error"}}
            for item in items
        ]

    if grade(row["checks"]) != grade(expected["checks"]):
        raise ValueError("Recorded checkpoint outcome disagrees with replay.")
    times = row["timings"]
    if (
        len(times) != len(expected["timings"])
        or any(not math.isfinite(ms) or ms < 0 for ms in times)
        or row["ms"] != round(sum(times), 1)
    ):
        raise ValueError("Timing data must cover each call and sum to the total.")


def validate(data, models):
    """Protect the reference dataset against mixed seeds or missing runs."""
    if (data["version"], data["endurance_version"], data["seed"]) != (2, 1, 0):
        raise ValueError("Public results require the v1 endurance tasks with seed 0.")

    def identity(m):
        return m["id"], m["revision"], m["vision"], m["name"]

    if sorted(map(identity, data["models"])) != sorted(map(identity, models)):
        raise ValueError("Model checkpoints must match the original benchmark.")
    suites = {
        k: n
        for k, n in benchmark.EXTENDED.items()
        if k not in benchmark.VISUAL or any(m["vision"] for m in models)
    }
    if data["suites"] != suites:
        raise ValueError("Incorrect suite sizes.")
    keys = {
        (suite, m["id"], i)
        for suite, count in suites.items()
        for m in models
        if m["vision"] or suite not in benchmark.VISUAL
        for i in range(count)
    }
    observed = [(r["suite"], r["model"], r["index"]) for r in data["results"]]
    if len(observed) != len(keys) or set(observed) != keys:
        raise ValueError("Incomplete or duplicated model attempts.")


def combine(reports, original):
    runs = sorted(reports, key=lambda d: d["created"])
    merged = {
        k: runs[0][k]
        for k in (
            "platform",
            "packages",
            "version",
            "device",
            "endurance_version",
            "seed",
        )
    }
    entries = {}
    results = []
    for run in runs:
        if any(run.get(k) != v for k, v in merged.items()) or run.get("partial"):
            raise ValueError(
                "Cannot mix different benchmark environments or incomplete runs."
            )
        for m in run["models"]:
            key = m["id"]
            old = entries.setdefault(key, m.copy())
            if m["revision"] != old["revision"]:
                raise ValueError("Model checkpoint changed between suites.")
            old["peak_allocated_mib"] = max(
                m.get("peak_allocated_mib", 0), old.get("peak_allocated_mib", 0)
            )
        if any(
            r["model"] not in {m["id"] for m in run["models"]}
            or r["suite"] not in run["suites"]
            for r in run["results"]
        ):
            raise ValueError("Unlisted model or suite.")
        results.extend(run["results"])
    sequence = {m["id"]: i for i, m in enumerate(original)}
    merged.update(
        created=runs[0]["created"],
        suites=benchmark.EXTENDED,
        models=sorted(entries.values(), key=lambda m: sequence[m["id"]]),
        results=results,
    )
    validate(merged, original)
    results.sort(key=lambda r: (r["suite"], sequence[r["model"]], r["index"]))
    for row in results:
        review(row)
    return merged


def write_csv(data, path):
    records = list(report.summaries(data))
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument(
        "--out", type=Path, required=True, help="New report path with a .json extension"
    )
    args = parser.parse_args()
    if (
        args.out.suffix != ".json"
        or args.out.exists()
        or args.out.with_suffix(".csv").exists()
    ):
        parser.error("Choose a new .json path with room for the matching CSV.")
    models = json.loads((ROOT / "local.json").read_text(encoding="utf-8"))["models"]
    merged = combine(
        [json.loads(path.read_text(encoding="utf-8")) for path in args.files], models
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(merged, ensure_ascii=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    write_csv(merged, args.out.with_suffix(".csv"))
    print("Verified", len(merged["results"]), "attempts across", len(models), "models.")


if __name__ == "__main__":
    main()
