"""Build a public routine gallery. Only the packaged synthetic examples enter this page."""

from collections import defaultdict
from datetime import datetime
from html import escape
import json
from shutil import copyfile
from statistics import median
from string import Template

from opendive import routines, sandbox
from .measurements import badge, short


def checked(data):
    if data["starters"] != routines.STARTERS:
        raise ValueError("Rerun all examples after changing the routines.")
    catalog = {s["routine"]["name"]: s for s in routines.STARTERS}
    pending = {
        (s["routine"]["name"], i, m["id"])
        for s in routines.STARTERS
        for i, _ in enumerate(s["examples"], 1)
        for m in data["models"]
    }
    groups = defaultdict(lambda: defaultdict(list))
    for row in data["results"]:
        name, case, model = row["routine"], row["case"], row["model"]
        pending.remove((name, case, model))
        source = catalog[name]
        values = source["examples"][case - 1]
        reference = routines.preview(source["routine"], values, sandbox.empty())
        if (
            row["values"] != values
            or row["request"] != reference["request"]
            or row["ms"] <= 0
        ):
            raise ValueError("Routine request, inputs or timing do not match.")
        expected = reference["frames"][-1]["state"]
        actual = sandbox.empty()
        if "error" not in row:
            actual = sandbox.simulate(actual, row["steps"])[-1]["state"]
        changes = routines.differences(expected, actual)
        if row["differences"] != changes or row["passed"] != (
            not changes and "error" not in row
        ):
            raise ValueError("Stored routine score disagrees with the sandbox.")
        groups[name][model].append(row)
    if pending:
        raise ValueError("Missing model attempts.")
    return groups


def examples(starter):
    options = []
    sections = []
    for num, values in enumerate(starter["examples"], 1):
        preview = routines.preview(starter["routine"], values, sandbox.empty())
        options.append(f'<option value="{num - 1}">Example {num}</option>')
        steps = "".join(
            f"<li>{escape(frame['message'])}</li>" for frame in preview["frames"]
        )
        sections.append(
            f'<div class="example"><p>{escape(preview["request"])}</p><ol>{steps}</ol></div>'
        )
    return f"""<div class="sample">
        <div class="sample-actions"><strong>Expected steps</strong>
        <select hidden class="sample-select" aria-label="Choose example">{"".join(options)}</select></div>
        {"".join(sections)}</div>"""


def trial(row):
    changes = "".join(
        f"<p><b>{escape(key.title())}</b> · Expected {escape(json.dumps(pair['expected'], ensure_ascii=False))} · Got {escape(json.dumps(pair['actual'], ensure_ascii=False))}</p>"
        for key, pair in row["differences"].items()
    )
    return f"""<article class="result">
        <div>{badge(row["passed"])} Example {row["case"]} · {short(row["ms"])}</div>
        <p>{escape(row["request"])}</p>
        <pre>{escape(json.dumps(row["steps"], ensure_ascii=False))}</pre>
        <span class="failure">{escape(row.get("error", ""))}</span>{changes}</article>"""


def scores(group, names, icon):
    rows = []
    for model, attempts in group.items():
        saved = sum(r["passed"] for r in attempts)
        ms = median(r["ms"] for r in attempts)
        details = "".join(
            trial(row) for row in sorted(attempts, key=lambda r: r["case"])
        )
        markup = f"""<details><summary>
            <strong>{icon(names[model])}{escape(names[model])}</strong>
            <span class="rate"><span class="track"><span style="width:{100 * saved / len(attempts)}%"></span></span>{saved} / {len(attempts)}</span>
            <span>{short(ms)}</span><span aria-hidden="true">+</span></summary>{details}</details>"""
        rows.append((-saved, ms, model, markup))
    return f"""<div class="panel group-panel">
      <div class="labels"><span>Model</span><span>Passed</span><span>Median</span></div>
      {"".join(r[-1] for r in sorted(rows))}</div>"""


def frame_results(data):
    groups = defaultdict(list)
    for r in data["results"]:
        groups[r["view"]].append(r)
    reports = []
    for key, title in [("window", "Active window"), ("trim", "Window with margins")]:
        cases = groups[key]
        if len(cases) != 5 or len(set(r["case"] for r in cases)) != 5:
            raise ValueError("Missing window check.")
        results = "".join(
            f'<p class="result">{badge(r["passed"])} {escape(r["case"].capitalize())}</p>'
            for r in cases
        )
        reports.append(f"""<details><summary><strong>{title}</strong><b>{sum(r["passed"] for r in cases)} / {len(cases)}</b>
            <span aria-hidden="true">+</span></summary>{results}</details>""")
    return "".join(reports)


def publish(out, data, here, url, repo, slug, icon):
    folder = out / "routines"
    folder.mkdir(exist_ok=True)
    for file in ("routine-scores.json", "window-view.json"):
        copyfile(data / file, folder / file)
    copyfile(here / "routines.js", folder / "routines.js")
    report = json.loads((data / "routine-scores.json").read_text(encoding="utf-8"))
    visibility = json.loads((data / "window-view.json").read_text(encoding="utf-8"))
    names = {r["id"]: r["name"] for r in report["models"]}
    groups = checked(report)
    tabs = []
    sections = []
    for starter in routines.STARTERS:
        obj = starter["routine"]
        title = obj["name"]
        key = slug(title)
        (folder / (key + ".json")).write_text(
            json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        tabs.append(f'<a href="#{key}">{escape(title)}</a>')
        sections.append(f"""<section class="routine-group group-results" id="{key}">
            <div class="sample-actions"><h2>{escape(title)}</h2><a download href="{key}.json">Get routine ↓</a></div>
            {examples(starter)}
            {scores(groups[title], names, icon)}</section>""")
    context = dict(
        url=url,
        repo=repo,
        models=len(names),
        attempts=len(report["results"]),
        tabs="".join(tabs),
        sections="".join(sections),
        device=escape(report["device"]),
        date=datetime.fromisoformat(report["created"]).strftime("%b %d, %Y"),
        checks=frame_results(visibility),
    )
    template = Template((here / "routines.html").read_text(encoding="utf-8"))
    (folder / "index.html").write_text(template.substitute(context), encoding="utf-8")
