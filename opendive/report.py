"""Summarize a CLI or browser benchmark JSON file as one CSV row per model and suite."""

import argparse
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path
from statistics import median

FAILURES = (
    "Invalid response",
    "Invalid action",
    "Wrong state",
    "Missed target",
    "Wrong outcome",
    "Step limit",
)


def metrics(cases, suite_size=None):
    """Shared score and timing columns for simulations and document grades."""
    durations = sorted(row["ms"] for row in cases)
    passed = sum(row["passed"] for row in cases)
    return {
        "passed": passed,
        "attempted": len(cases),
        "suite_size": suite_size if suite_size is not None else len(cases),
        "pass_pct": round(100 * passed / len(cases), 2),
        "median_ms": round(median(durations), 2),
        "p95_ms": durations[math.ceil(0.95 * len(cases)) - 1],
    }


def summaries(report):
    if report.get("version") != 2:
        raise ValueError("Expected an Open Dive version 2 report.")
    for model in report["models"]:
        for suite, total in report["suites"].items():
            cases = [
                r
                for r in report["results"]
                if r["suite"] == suite and r["model"] == model["id"]
            ]
            if not cases:
                continue
            successes = [row["ms"] for row in cases if row["passed"]]
            failures = Counter(r["failure"] for r in cases if not r["passed"])
            yield {
                "model": model["id"],
                "suite": suite,
                **metrics(cases, total),
                "median_success_ms": round(median(successes), 2) if successes else "",
                "calls": sum(len(r["timings"]) for r in cases),
                "model_peak_mib": model.get("peak_allocated_mib", ""),
                **{k.lower().replace(" ", "_"): failures[k] for k in FAILURES},
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    records = list(summaries(json.loads(args.report.read_text())))
    if not records:
        parser.error("No attempted cases in this report.")
    writer = csv.DictWriter(
        sys.stdout, fieldnames=list(records[0]), lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(records)


if __name__ == "__main__":
    main()
