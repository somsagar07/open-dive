"""Static scores and request-level links for long benchmark traces."""

from collections import defaultdict
from html import escape
from opendive import report


def stats(model, rows):
    return dict(
        model=model,
        **report.metrics(rows),
        correct=sum(r["correct"] for r in rows),
        total=sum(r["total"] for r in rows),
        prefix=max(r["prefix"] for r in rows),
        saved=sum(len(r["checks"]) for r in rows),
        marathon=sum(r["correct"] for r in rows if r["group"] == "Marathon"),
    )


def samples(suite, items, key):
    groups = defaultdict(list)
    for row in items:
        label = f"{row['total']} requests" if suite == "projects" else row["group"]
        groups[label].append(row)
    result = []
    for label, rows in groups.items():
        row = max(rows, key=lambda it: it["correct"])
        link = f"../../#{suite}/{key}/{row['index'] + 1}"
        result.append(
            f'<li><span>{escape(label)}</span><b>{sum(r["correct"] for r in rows)} / {sum(r["total"] for r in rows)}</b><a href="{link}">Replay ↗</a></li>'
        )
    return "".join(result)


def progress(suite, rows, names, slug):
    """Show the two full-length projects and the longest four visual queues."""
    projects = suite == "projects"
    unit = "request" if projects else "record"
    groups = defaultdict(list)
    for (s, _), items in rows.items():
        if s != suite:
            continue
        for row in items:
            if (projects and row["group"] == "Marathon") or (
                not projects and row["total"] == 20
            ):
                groups[row["index"]].append(row)
    charts = []
    options = []
    for index in sorted(groups, reverse=projects):
        cases = groups[index]
        size = cases[0]["total"]
        title = escape(cases[0]["title"])
        options.append(f'<option value="{index}">{title}</option>')
        lines = []
        for row in sorted(cases, key=lambda it: (-it["correct"], -it["prefix"])):
            model = names[row["model"]]
            href = f"#{suite}/{slug(model)}/{index + 1}"
            cells = []
            for j in range(size):
                label = f"{model} · {unit.title()} {j + 1}"
                if j < len(row["checks"]):
                    check = row["checks"][j]
                    state = "correct" if check["passed"] else "missed"
                    label = escape(label + " · " + state)
                    cells.append(
                        f'<a class="cell {state}" href="{href}/{j + 1}" title="{label}" aria-label="{label}"></a>'
                    )
                else:
                    cells.append(
                        f'<span class="cell" title="{escape(label)} · Not reached"></span>'
                    )
            lines.append(
                f'<div class="progress-model"><a href="{href}">{escape(model)}</a><div class="cells">{"".join(cells)}</div><b>{row["correct"]} / {size}</b></div>'
            )
        charts.append(
            f'<div class="progress-grid" data-case="{index}" style="--length:{size}"><h4>{title}</h4>{"".join(lines)}</div>'
        )
    label = "Marathon results" if projects else "Long queues"
    return f"""<div class="timeline">
      <div class="timeline-head"><h3>{label}</h3>
      <select class="progress-pick" aria-label="Select a long {unit} sequence">{"".join(options)}</select></div>
      <p>Each square represents one {unit}. Select a colored square to see what happened.</p>
      <div class="legend"><span><i class="correct"></i>Correct</span><span><i class="missed"></i>Missed</span><span><i></i>Not reached</span></div>
      {"".join(charts)}</div>"""
