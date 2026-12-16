"""Build the public leaderboard from the same measured reports as the local app."""

import base64
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from html import escape
from pathlib import Path
from shutil import copyfile
from string import Template

from benchmarks import endurance
from opendive import benchmark, projects, report
from opendive.workflows import WORKFLOWS
from . import endurance_view, measurements, play, routine_page

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "benchmarks"
URL = "https://somsagar07.github.io/open-dive/"
REPO = "https://github.com/somsagar07/open-dive"
SUITES = {
    "sandbox": (
        "Basics",
        "Create folders, take notes and manage tasks. Each request starts in a fresh workspace.",
    ),
    "workflows": (
        "Workflows",
        "Plan across apps, work with existing data and handle follow-up requests. Every turn has to pass.",
    ),
    "vision": (
        "Targeting",
        "One screenshot, one click. Find the right button, calendar slot or bar in a chart.",
    ),
    "interactive": (
        "Interactive",
        "Complete a task on a changing screen. The model gets a new screenshot after each action and up to six actions.",
    ),
    "writer": (
        "Writer",
        "Four tasks in LibreOffice Writer on Linux. A grader checks the saved document. This is a small, adapted OSWorld pilot.",
    ),
    "projects": (
        "Projects",
        "Work across apps for 4 to 24 requests. A miss ends the project. The two marathons continue for 32 and 48 requests, keeping every earlier edit.",
    ),
    "screen-runs": (
        "Screen runs",
        "Give a model one goal for 4 to 20 changing forms. Each form takes at least three clicks. The longest queues need 60 correct clicks.",
    ),
}
WRITER_TASKS = {
    "has_page_numbers_in_footers": "Put page numbers at the bottom left of every page.",
    "compare_font_names": "Use Times New Roman throughout the document.",
    "is_first_line_centered": "Center the heading.",
    "contains_page_break": "Insert a blank page after the current page.",
}
ICONS = {
    "projects": "M3 7l9-5 9 5-9 5-9-5m0 5 9 5 9-5M3 17l9 5 9-5",
    "screen-runs": "M3 4h18v13H3z M9 21h6 M12 17v4 M10 8l5 2.5-5 2.5z",
    "sandbox": "M12 2 3 7v10l9 5 9-5V7z M3 7l9 5 9-5M12 12v10M7.5 4.5l9 5",
    "workflows": "M3 6l2 2 4-5m3 3h9M3 13l2 2 4-5m3 3h9M3 20h18",
    "vision": "M2 12q10-16 20 0-10 16-20 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "interactive": "M3 4h18v13H3z M8 21h8m-4-4v4",
    "writer": "M5 3h14q2 0 2 2v9l-7 7H5q-2 0-2-2V5q0-2 2-2M14 21v-7h7M7 8h9M7 12h4",
    "arrow": "m9 6 6 6-6 6",
}


def icon(key):
    return f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="{ICONS[key]}"/></svg>'


def model_icon(name):
    if not name.startswith("Qwen"):
        return icon("sandbox")
    paths = "".join(
        f'<path transform="rotate({a})" d="M-11 -4 -5 -15H6L12 -5H7L3.5 -11H-2.5L-6 -4 -2 3H-7Z"/>'
        for a in (0, 120, 240)
    )
    return f'<svg class="qwen" viewBox="-18 -18 36 36" aria-hidden="true">{paths}</svg>'


def slug(name):
    return re.sub("[^a-z0-9]+", "-", name.lower()).strip("-")


def time_label(ms):
    return f"{ms / 1000:.2f} s" if ms >= 1000 else f"{ms:.0f} ms"


def traces(out, suite, model, items):
    cases = []
    for row in items:
        item = dict(row)
        if suite in benchmark.EXTENDED:
            frames = []
            endurance.review(row, frames)
            if suite == "projects":
                item["initial"] = projects.project(row["index"]).initial
            else:
                item["frames"] = []
                for frame in frames:
                    buf = io.BytesIO()
                    frame.save(buf, "PNG")
                    png = buf.getvalue()
                    name = hashlib.sha256(png).hexdigest()[:24] + ".png"
                    (out / "screens" / name).write_bytes(png)
                    item["frames"].append(name)
        elif suite in benchmark.VISUAL:
            item["frames"] = []
            for step in range(len(row["timings"])):
                preview = benchmark.preview(suite, row["index"], row["actions"][:step])
                png = base64.b64decode(preview["png"])
                name = hashlib.sha256(png).hexdigest()[:24] + ".png"
                (out / "screens" / name).write_bytes(png)
                item["frames"].append(name)
        elif suite != "writer":
            fixtures = benchmark.CASES if suite == "sandbox" else WORKFLOWS
            item["initial"] = fixtures[row["index"]][1]
        cases.append(item)
    dest = out / "attempts" / f"{suite}-{slug(model)}.json"
    dest.write_text(
        json.dumps(cases, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )


def table(suite, rows, names):
    title, intro = SUITES[suite]
    columns = ["Model", "Success rate", "Passed", "Median", "P95"]
    if suite != "writer":
        columns.append("Peak GPU")
    long = suite in benchmark.EXTENDED
    if long:
        columns = [
            "Model",
            "Correct",
            "Passed",
            "Median",
            "Best start",
            "Marathons" if suite == "projects" else "Saved",
        ]
    headers = "".join(
        f'<th scope="col" class="col-{j}"><button data-column="{j}">{label}</button></th>'
        for j, label in enumerate(columns)
    )
    body = []
    for row in sorted(
        rows, key=lambda r: (-r.get("correct", r["pass_pct"]), r["median_ms"])
    ):
        name = names[row["model"]]
        key = slug(name)
        pct = row["pass_pct"]
        cells = [
            f'<a href="#{suite}/{key}">{model_icon(name)}<span>{escape(name)}</span></a>',
            f'<span class="rate"><span class="track"><span style="width:{pct}%"></span></span>{pct:.0f}%</span>',
            f'{row["passed"]} <span class="dim">/ {row["attempted"]}</span>',
            time_label(row["median_ms"]),
            time_label(row["p95_ms"]),
        ]
        values = [name.lower(), pct, row["passed"], row["median_ms"], row["p95_ms"]]
        if long:
            correct, total = row["correct"], row["total"]
            pct = 100 * correct / total
            cells[1] = (
                f'<span class="rate"><span class="track"><span style="width:{pct:.2f}%"></span></span>{correct} / {total}</span>'
            )
            cells[4] = str(row["prefix"])
            extra = row["marathon"] if suite == "projects" else row["saved"]
            cells.append(f"{extra} / {80 if suite == 'projects' else total}")
            values[1] = correct
            values[4] = row["prefix"]
            values.append(extra)
        elif suite != "writer":
            cells.append(f"{row['model_peak_mib'] / 1024:.2f} GiB")
            values.append(row["model_peak_mib"])
        content = "".join(
            f'<td class="col-{j}" data-value="{escape(str(v))}">{c}</td>'
            for j, (v, c) in enumerate(zip(values, cells))
        )
        body.append(
            f'<tr data-key="{key}">{content}<td class="arrow">{icon("arrow")}</td></tr>'
        )
    if long:
        unit = "requests" if suite == "projects" else "records"
        intro += f" Correct counts individual {unit}, including zero credit for those never reached. Passed counts perfect runs. Best start counts correct {unit} before the first miss."
    return f"""<section class="suite" id="{suite}" aria-label="{title}">
      <h2>{title}</h2><p class="intro">{intro}</p>
      <div class="panel"><table aria-label="{title} results"><thead>
        <tr>{headers}<th aria-label="Details"></th></tr>
      </thead><tbody>{"".join(body)}</tbody></table></div></section>"""


def structured_data(description, created):
    dataset = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": "Open Dive desktop agent benchmarks",
        "description": description,
        "url": URL,
        "dateModified": created,
        "creator": {
            "@type": "Person",
            "name": "somsagar07",
            "url": "https://github.com/somsagar07",
        },
        "license": REPO + "/blob/main/LICENSE",
        "isPartOf": {
            "@type": "SoftwareSourceCode",
            "name": "Open Dive",
            "codeRepository": REPO,
        },
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": mime, "contentUrl": URL + f}
            for f, mime in [
                ("summary.csv", "text/csv"),
                ("local.json", "application/json"),
                ("osworld-writer.json", "application/json"),
                ("endurance.json", "application/json"),
                ("endurance.csv", "text/csv"),
            ]
        ],
    }
    return json.dumps(dataset, ensure_ascii=False).replace("<", r"\u003c")


def suite_report(suite, key, items):
    """Show the distribution across task groups and link to one actual attempt each."""
    stats = report.metrics(items)
    title, intro = SUITES[suite]
    link = f"../../#{suite}/{key}"
    groups = defaultdict(list)
    failures = Counter()
    for number, row in enumerate(items, 1):
        group = row.get("group", row["task"] if suite == "writer" else title)
        groups[group].append((number, row))
        if row.get("failure"):
            failures[row["failure"]] += 1
    breakdown = []
    for label, attempts in groups.items():
        passed = sum(r["passed"] for _, r in attempts)
        example = next((n for n, r in attempts if not r["passed"]), attempts[0][0])
        action = "View failure" if passed < len(attempts) else "View pass"
        breakdown.append(
            f"<li><span>{escape(label)}</span><b>{passed} / {len(attempts)}</b>"
            f'<a href="{link}/{example}">{action} ↗</a></li>'
        )
    reasons = " · ".join(
        f"{escape(reason)} ({count})" for reason, count in failures.most_common()
    )
    if suite in benchmark.EXTENDED:
        breakdown = [endurance_view.samples(suite, items, key)]
        intro += (
            " Counts below show correct requests or records out of all those scheduled."
        )
    return f"""<section id="{suite}" class="panel suite-report">
        <div class="summary"><h2><a href="{link}">{title} ↗</a></h2>
          <strong>{stats["pass_pct"]:.0f}% <span>· {stats["passed"]} / {stats["attempted"]} passed</span></strong>
        </div>
        <p>{intro}</p>
        <ul>{"".join(breakdown)}</ul>
        <div class="meta"><span>{time_label(stats["median_ms"])} median · {time_label(stats["p95_ms"])} P95</span>
          <span>{reasons}</span></div>
        </section>"""


def model_pages(out, local, rows, date):
    template = Template((HERE / "model.html").read_text(encoding="utf-8"))
    for model in local["models"]:
        mid = model["id"]
        key = slug(model["name"])
        name = escape(model["name"].replace("Qwen3 VL", "Qwen3-VL"))
        path = f"models/{key}/"
        folder = out / path
        folder.mkdir(parents=True, exist_ok=True)
        data = {s: rows[s, mid] for s in SUITES if (s, mid) in rows}
        flows = report.metrics(data["workflows"])
        peak = f"{model['peak_allocated_mib'] / 1024:.2f}"
        description = (
            f"{name} passed {flows['passed']} of {flows['attempted']} computer workflows "
            f"with {time_label(flows['median_ms'])} median inference time. Peak GPU allocation "
            f"was {peak} GiB. See task results and recorded attempts."
        )
        content = template.substitute(
            name=name,
            description=description,
            canonical=URL + path,
            url=URL,
            repo=REPO,
            capability="Vision and text" if model["vision"] else "Text only",
            date=date,
            device=escape(local["device"]),
            tasks=sum(map(len, data.values())),
            peak=peak,
            checkpoint=escape(f"https://huggingface.co/{mid}/tree/{model['revision']}"),
            reports="".join(suite_report(s, key, items) for s, items in data.items()),
        )
        (folder / "index.html").write_text(content, encoding="utf-8")
        yield path, f'<a href="{path}">{model_icon(name)}{name}</a>'


def build(out):
    local, writer = (
        json.loads((DATA / f).read_text(encoding="utf-8"))
        for f in ("local.json", "osworld-writer.json")
    )
    if local["suites"] != benchmark.SUITES:
        raise ValueError("The recorded data does not cover the current task set.")
    names = {m["id"]: m["name"] for m in local["models"]}
    if len({slug(n) for n in names.values()}) != len(names):
        raise ValueError("Model links must be unique.")
    extra = json.loads((DATA / "endurance.json").read_text(encoding="utf-8"))
    endurance.validate(extra, local["models"])
    attempts = len(local["results"]) + len(writer["results"]) + len(extra["results"])
    sizes = dict(local["suites"], writer=len(WRITER_TASKS), **benchmark.EXTENDED)
    tasks = sum(sizes.values())
    rows = defaultdict(list)
    for r in local["results"] + extra["results"]:
        rows[r["suite"], r["model"]].append(r)
    for r in writer["results"]:
        rows["writer", r["model"]].append(
            dict(
                r,
                task=WRITER_TASKS[r["metric"]],
                suite="writer",
                passed=r["score"] == 1,
                ms=r["inference_ms"],
            )
        )
    expected = {
        (s, m["id"])
        for s in sizes
        for m in local["models"]
        if m["vision"] or s not in benchmark.VISUAL | {"writer"}
    }
    if rows.keys() != expected:
        raise ValueError("Missing or unexpected model and suite combination.")
    for (s, mid), items in rows.items():
        if s in benchmark.EXTENDED:
            items.sort(key=lambda row: row["index"])
        ids = {r["metric"] if s == "writer" else r["index"] for r in items}
        if len(items) != sizes[s] or ids != (
            set(WRITER_TASKS) if s == "writer" else set(range(sizes[s]))
        ):
            raise ValueError(f"Missing or duplicate attempts in {s} for {mid}.")

    out.mkdir(parents=True, exist_ok=True)
    for folder in ("screens", "attempts"):
        (out / folder).mkdir(exist_ok=True)
    endurance.write_csv(extra, out / "endurance.csv")
    if (out / "endurance.csv").read_text() != (DATA / "endurance.csv").read_text():
        raise ValueError("Extended CSV disagrees with the measured traces.")
    for file in ("local.json", "osworld-writer.json", "summary.csv", "endurance.json"):
        copyfile(DATA / file, out / file)
    for file in ("style.css", "app.js"):
        copyfile(HERE / file, out / file)
    copyfile(ROOT / "opendive/web/mark.svg", out / "mark.svg")
    copyfile(ROOT / "docs/leaderboard.png", out / "leaderboard.png")

    groups = defaultdict(list)
    for row in report.summaries(local):
        groups[row["suite"]].append(row)
    for (suite, mid), items in rows.items():
        if suite == "writer":
            groups[suite].append(dict(model=mid, **report.metrics(items)))
        elif suite in benchmark.EXTENDED:
            groups[suite].append(endurance_view.stats(mid, items))
    tabs, tables = [], []
    for suite, (title, _) in SUITES.items():
        tabs.append(
            f'<a href="#{suite}">{icon(suite)}{title} <span>{sizes[suite]}</span></a>'
        )
        html = table(suite, groups[suite], names)
        if suite in benchmark.EXTENDED:
            html = (
                html.removesuffix("</section>")
                + endurance_view.progress(suite, rows, names, slug)
                + "</section>"
            )
        tables.append(html)

    created = datetime.fromisoformat(extra["created"])
    profiles = dict(model_pages(out, local, rows, created.strftime("%b %d, %Y")))
    measurements.publish(out, DATA, HERE, URL, REPO, slug, model_icon)
    routine_page.publish(out, DATA, HERE, URL, REPO, slug, model_icon)
    description = (
        f"Compare {len(names)} open models across {tasks} computer use tasks. "
        "See success rates, latency, GPU memory and step-by-step replays from Open Dive, a local AI desktop assistant."
    )
    html = Template((HERE / "index.html").read_text(encoding="utf-8")).substitute(
        url=URL,
        repo=REPO,
        description=escape(description),
        structured=structured_data(description, created.date().isoformat()),
        models=len(names),
        tasks=tasks,
        attempts=f"{attempts:,}",
        tabs="".join(tabs),
        profiles="".join(profiles.values()),
        tables="".join(tables),
        date=created.strftime("%b %d, %Y"),
        device=escape(local["device"]),
    )
    (out / "index.html").write_text(html, encoding="utf-8")
    play.publish(out, local, URL, REPO, slug)
    demo = out / "demo"
    demo.mkdir(exist_ok=True)
    for file in ("demo.css", "kyoto.mp4", "poster.png", "preview.png"):
        copyfile(HERE / "demo" / file, demo / file)
    template = Template((HERE / "demo/index.html").read_text(encoding="utf-8"))
    (demo / "index.html").write_text(
        template.substitute(
            url=URL + "demo/",
            repo=REPO,
            description=(
                "Watch Qwen3 1.7B create a folder, note and task in the Open Dive sandbox. "
                "Replay a calendar success and a failure with Qwen3-VL 8B. No installation required."
            ),
        ),
        encoding="utf-8",
    )
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        + "".join(
            f"<url><loc>{URL}{path}</loc></url>"
            for path in ["", "demo/", "play/", "capabilities/", "routines/", *profiles]
        )
        + "</urlset>\n",
        encoding="utf-8",
    )
    for (suite, mid), items in rows.items():
        traces(out, suite, names[mid], items)
    print(f"Built {len(rows)} model reports with {attempts:,} attempts in {out}")


if __name__ == "__main__":
    build(ROOT / "dist" / "leaderboard")
