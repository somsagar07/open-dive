"""Static task-level drill-downs for the focused model and control checks."""

from collections import defaultdict
import csv
from datetime import datetime
from html import escape
import json
from shutil import copyfile
from statistics import median
from string import Template

from opendive import capabilities as cap, report

EXPLANATIONS = (
    "Use a preference when the user doesn’t repeat it in the current request.",
    "Recover the exact project name from the previous request.",
    "Follow a changed instruction without carrying out the abandoned request.",
    "Read one requested number from a project board.",
    "Find the requested control for a circle, arrow, underline or box. Rendering is tested under App controls.",
    "Identify which project’s count changed between two screenshots.",
    "Point to the requested button, then propose the right click when the user asks for it.",
    "Carry the exact value from the project board into a focused field in a second simulated window.",
    "Choose a start point on the requested card and an endpoint inside the requested drop zone.",
    "Locate the right button in one inference on a 960 × 600 screenshot.",
    "Try the same buttons on reduced 800 × 500 screenshots.",
)


def short(ms):
    return f"{ms / 1000:.2f} s" if ms >= 1000 else f"{ms:.0f} ms"


def badge(passed):
    return (
        '<span class="badge pass">Pass</span>'
        if passed
        else '<span class="badge">Fail</span>'
    )


def trial(row):
    expected = escape(json.dumps(row["expected"], ensure_ascii=False))
    steps = escape(json.dumps(row["steps"], ensure_ascii=False))
    context = escape(" · ".join(row.get("context", [])))
    message = escape(row.get("error", ""))
    return f"""<article class="result">
        <div>{badge(row["passed"])} {short(row["ms"])}</div>
        <small>{context}</small><p>{escape(row["task"])}</p><small>Expected · {expected}</small>
        <pre>{steps}</pre><span class="failure">{message}</span></article>"""


def model_group(name, slug, items, names, table, icon):
    scores = []
    for model, rows in items.items():
        if len(rows) != 4:
            raise ValueError("Each capability needs four attempts per eligible model.")
        scores.append(dict(model=model, group=name, **report.metrics(rows)))
    scores.sort(key=lambda s: (-s["passed"], s["median_ms"]))
    table.writerows(scores)
    parts = []
    for score in scores:
        model = score["model"]
        attempts = "".join(trial(r) for r in items[model])
        parts.append(f"""<details><summary>
            <strong>{icon(names[model])}{escape(names[model])}</strong>
            <span class="rate"><span class="track"><span style="width:{score["pass_pct"]}%"></span></span>{score["passed"]} / 4</span>
            <span>{short(score["median_ms"])}</span><span aria-hidden="true">+</span>
            </summary>{attempts}</details>""")
    description = EXPLANATIONS[cap.GROUPS.index(name)]
    return f"""<section class="group-results" id="{slug(name)}"><h2>{escape(name)}</h2>
        <p class="intro">{description}</p><div class="panel group-panel">
        <div class="labels"><span>Model</span><span>Passed</span><span>Median</span></div>
        {"".join(parts)}</div></section>"""


def click_results(rows, models, icon):
    """Grade X11 events again and check every model ran each target both ways."""
    by_detail = {d: defaultdict(list) for d in ("full", "fast")}
    vision = {m["id"]: m for m in models if m["vision"]}
    pending = {(m, i, d) for m in vision for i in range(1, 5) for d in by_detail}
    for r in rows:
        model, setting = r["model"], r["detail"]
        pending.remove((model, int(r["case"]), setting))
        if vision[model]["revision"] != r["revision"]:
            raise ValueError("Native trial used a different checkpoint.")
        a, b, c, d = map(int, r["target"].split())
        status = r["result"]
        if status in ("hit", "miss"):
            inside = a <= int(r["x"]) <= c and b <= int(r["y"]) <= d
            if inside != (status == "hit"):
                raise ValueError("Recorded event did not match the grade.")
        elif (
            status not in ("paused", "no click", "invalid response", "stale screen")
            or r["x"]
            or r["y"]
        ):
            raise ValueError("Unexpected trial outcome.")
        if not 0 < float(r["model_ms"]) < float(r["elapsed_ms"]):
            raise ValueError("Invalid trial times.")
        by_detail[setting][model].append(r)
    if pending:
        raise ValueError("Missing native click attempts.")
    sections = []
    for setting, groups in by_detail.items():
        parts = []
        for model, trials in groups.items():
            hits = [float(r["elapsed_ms"]) for r in trials if r["result"] == "hit"]
            elapsed = median(hits) if hits else 0
            cases = []
            for r in trials:
                kind = r["result"]
                event = (
                    f"Click at ({r['x']}, {r['y']})" if r["x"] else "No click delivered"
                )
                cases.append(f"""<article class="result">
                    {badge(kind == "hit")} {escape(r["task"])}<p>{escape(kind.capitalize())} · {short(float(r["elapsed_ms"]))} elapsed · {short(float(r["model_ms"]))} inference</p>
                    <small>{event} · Target rectangle [{escape(r["target"])}]</small></article>""")
            name = vision[model]["name"]
            summary = f"""<details><summary><strong>{icon(name)}{escape(name)}</strong>
                <span>{len(hits)} / {len(trials)}</span><span>{short(elapsed) if hits else "—"}</span>
                <span aria-hidden="true">+</span></summary>{"".join(cases)}</details>"""
            parts.append((-len(hits), elapsed, name, summary))
        label = (
            "Full detail · 1200 × 750"
            if setting == "full"
            else "Fast detail · 800 × 500"
        )
        sections.append(f"""<h3>{label}</h3><div class="panel">
            <div class="labels"><span>Model</span><span>Hits</span><span>Median</span></div>
            {"".join(p[-1] for p in sorted(parts))}</div>""")
    return "".join(sections)


def control_results(data):
    groups = defaultdict(list)
    for r in data["results"]:
        groups[r["group"]].append(r)
    chunks = []
    for name, items in groups.items():
        n = sum(r["passed"] for r in items)
        cases = []
        for r in items:
            elapsed = f" · {short(r['elapsed_ms'])}" if "elapsed_ms" in r else ""
            cases.append(f"""<article class="result">{badge(r["passed"])} {escape(r["trial"])}{elapsed}
                         <p>{escape(r["detail"])}</p></article>""")
        opened = " open" if n < len(items) else ""
        chunks.append(f"""<details{opened}><summary><strong>{escape(name)}</strong><b>{n} / {len(items)}</b>
                <span aria-hidden="true">+</span></summary>{"".join(cases)}</details>""")
    return "".join(chunks)


def publish(out, data, here, url, repo, slug, icon):
    folder = out / "capabilities"
    folder.mkdir(exist_ok=True)
    for name in ("capabilities.json", "controls.json", "reaction.csv"):
        copyfile(data / name, folder / name)
    with (data / "reaction.csv").open(encoding="utf-8", newline="") as f:
        clicks = list(csv.DictReader(f))
    copyfile(here / "groups.js", folder / "groups.js")
    model, tools = (
        json.loads((data / name).read_text(encoding="utf-8"))
        for name in ("capabilities.json", "controls.json")
    )
    names = {m["id"]: m["name"] for m in model["models"]}
    groups = defaultdict(lambda: defaultdict(list))
    missing = {
        (m["id"], i)
        for m in model["models"]
        for i in range(cap.COUNT if m["vision"] else cap.TEXT * 4)
    }
    for row in model["results"]:
        missing.remove((row["model"], row["index"]))
        if row["group"] != cap.GROUPS[row["index"] // 4]:
            raise ValueError("Capability group mismatch.")
        groups[row["group"]][row["model"]].append(row)
    if missing:
        raise ValueError("Missing capability rows.")
    with (folder / "capabilities.csv").open("w", encoding="utf-8", newline="") as f:
        table = csv.DictWriter(
            f,
            fieldnames=[
                "model",
                "group",
                "passed",
                "attempted",
                "suite_size",
                "pass_pct",
                "median_ms",
                "p95_ms",
            ],
            lineterminator="\n",
        )
        table.writeheader()
        sections = "".join(
            model_group(g, slug, groups[g], names, table, icon) for g in cap.GROUPS
        )
    links = "".join(f'<a href="#{slug(g)}">{escape(g)}</a>' for g in cap.GROUPS)
    markup = Template(
        (here / "capabilities.html").read_text(encoding="utf-8")
    ).substitute(
        description="Compare local AI agents on following instructions, answering screen questions, reading changes and working across windows. Explore voice and desktop controls.",
        url=url,
        repo=repo,
        models=len(names),
        attempts=len(model["results"]),
        clicks=len(clicks),
        click_date=datetime.fromisoformat(clicks[0]["date"]).strftime("%b %d, %Y"),
        timings=click_results(clicks, model["models"], icon),
        checks=len(tools["results"]),
        passed=sum(r["passed"] for r in tools["results"]),
        links=links,
        sections=sections,
        device=escape(model["device"]),
        date=datetime.fromisoformat(model["created"]).strftime("%b %d, %Y"),
        results=control_results(tools),
    )
    (folder / "index.html").write_text(markup, encoding="utf-8")
