"""Compare installed models on each of the built-in routine examples."""

import argparse
from datetime import datetime, UTC
from importlib.metadata import version, PackageNotFoundError
import json
from pathlib import Path
import platform

from opendive import benchmark, models, routines


def trials(model):
    for starter in routines.STARTERS:
        for case, values in enumerate(starter["examples"], 1):
            item = starter["routine"]
            yield dict(
                routine=item["name"],
                case=case,
                values=values,
                **routines.judge(model, item, values),
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", action="append", help="Repeat to compare installed local models."
    )
    parser.add_argument("--out", type=Path, default=Path("routine-scores.json"))
    args = parser.parse_args()
    selected = [
        m
        for m in models.available()
        if m["id"] != "rules" and (not args.model or m["id"] in args.model)
    ]
    if not selected or (args.model and {m["id"] for m in selected} != set(args.model)):
        parser.error("Choose an installed model with python -m opendive models.")
    packages = {}
    for package in ("torch", "transformers"):
        try:
            packages[package] = version(package)
        except PackageNotFoundError:
            pass
    report = dict(
        created=datetime.now(UTC).isoformat(),
        platform=platform.system(),
        packages=packages,
        models=selected,
        starters=routines.STARTERS,
        results=[],
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    for m in selected:
        mid = m["id"]
        if m["provider"] == "Transformers":
            import torch

            models.unload()
            device = models.inference_device(torch)
            report["device"] = (
                torch.cuda.get_device_name() if device == "cuda" else device
            )
            m["revision"] = benchmark.revision(mid)
        models.generate(mid, 'Reply with {"ok":true}', limit=12)
        for row in trials(mid):
            report["results"].append(row)
            print(
                m["name"],
                row["routine"],
                row["case"],
                row["passed"],
                row["ms"],
                flush=True,
            )
        tmp = args.out.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        tmp.replace(args.out)


if __name__ == "__main__":
    main()
