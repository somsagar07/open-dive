"""Compile click choices for a static challenge using the benchmark's actual grader."""

import json
from copy import deepcopy
from pathlib import Path
from shutil import copyfile
from string import Template

from opendive import interactive

ASSETS = Path(__file__).parent / "play"
FEATURED = "Qwen/Qwen3-VL-8B-Instruct"


def fields(scene):
    if scene.kind == "Preferences":
        return [
            {
                "heading": "Options",
                "buttons": [
                    dict(key=f"option{i}", label=interactive.OPTIONS[i])
                    for i in ((j + scene.layout) % 5 for j in range(5))
                ],
            }
        ]
    return [
        dict(
            heading=heading,
            buttons=[dict(key=f"choice{g}{i}", label=t) for i, t in enumerate(values)],
        )
        for g, (heading, values) in enumerate(interactive.CHOICES[scene.kind])
    ]


def selected(scene):
    if scene.kind == "Preferences":
        return [f"option{i}" for i in sorted(scene.enabled)]
    return [f"choice{i}{n}" for i, n in enumerate(scene.values) if n is not None]


def explanation(screen):
    if screen.kind in interactive.CHOICES and screen.error.startswith("Submitted "):
        empty = [
            field.lower()
            for (field, _), value in zip(
                interactive.CHOICES[screen.kind], screen.values
            )
            if value is None
        ]
        if empty:
            return f"The {' and '.join(empty)} {'was' if len(empty) == 1 else 'were'} left blank."
    return screen.error


def graph(start):
    """Enumerate each reachable selection and apply real center clicks to it."""
    pending = [start]
    ids = {tuple(selected(start)): 0}
    states = []
    for screen in pending:
        screen.render()
        moves = {}
        for key, (x, y, r, b) in screen.boxes.items():
            new = deepcopy(screen)
            action = dict(
                action="click",
                x=round((x + r) * 500 / (screen.size[0] - 1)),
                y=round((y + b) * 500 / (screen.size[1] - 1)),
            )
            if new.step(action) != key:
                raise ValueError(f"Inactive control {key}")
            if new.finished:
                moves[key] = dict(passed=new.passed, error=explanation(new))
            else:
                identity = tuple(selected(new))
                if identity not in ids:
                    ids[identity] = len(pending)
                    pending.append(new)
                moves[key] = ids[identity]
        states.append(dict(on=selected(screen), moves=moves))
    return states


def opponent(row, model, labels):
    scene = interactive.Screen(row["index"])
    steps = []
    for action in row["actions"]:
        scene.render()
        key = scene.step(action)
        if action["action"] == "click":
            steps.append(labels.get(key, "Missed the controls"))
        else:
            steps.append(action["action"].capitalize())
    if (
        row["task"] != scene.request
        or row["passed"] != scene.passed
        or len(steps) > interactive.LIMIT
    ):
        raise ValueError("Challenge replay disagrees with the benchmark.")
    return dict(
        id=model["id"],
        name=model["name"],
        passed=row["passed"],
        steps=steps,
        error=explanation(scene) or row.get("error", ""),
        failure=row.get("failure", ""),
    )


def challenge(report):
    vision = sorted(
        [m for m in report["models"] if m["vision"]], key=lambda m: m["id"] != FEATURED
    )
    if not vision or vision[0]["id"] != FEATURED:
        raise ValueError("Missing featured model.")
    records = {}
    for row in report["results"]:
        if row["suite"] != "interactive":
            continue
        key = (row["model"], row["index"])
        if key in records:
            raise ValueError("Duplicate challenge result.")
        records[key] = row

    def prepare(index):
        screen = interactive.Screen(index)
        groups = fields(screen)
        operation = getattr(screen, "operation", "Save")
        labels = {b["key"]: b["label"] for g in groups for b in g["buttons"]}
        labels.update(save=operation, cancel="Cancel")
        if any((m["id"], index) not in records for m in vision):
            raise ValueError("Missing challenge attempt.")
        participants = [opponent(records[m["id"], index], m, labels) for m in vision]
        return dict(
            index=index,
            kind=screen.kind,
            task=screen.request,
            groups=groups,
            submit=operation,
            states=graph(screen),
            models=participants,
        )

    return dict(
        limit=interactive.LIMIT,
        sets=[[prepare(base + i) for base in (12, 16, 8)] for i in range(4)],
    )


def publish(out, report, url, repo, slug):
    data = challenge(report)
    for group in data["sets"]:
        for case in group:
            for m in case["models"]:
                m["link"] = f"../#interactive/{slug(m['name'])}/{case['index'] + 1}"
    dest = out / "play"
    dest.mkdir(exist_ok=True)
    for name in ("play.css", "play.js"):
        copyfile(ASSETS / name, dest / name)
    template = Template((ASSETS / "index.html").read_text(encoding="utf-8"))
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    (dest / "index.html").write_text(
        template.substitute(url=url + "play/", repo=repo, data=payload),
        encoding="utf-8",
    )
    preview = ASSETS / "preview.png"
    if preview.is_file():
        copyfile(preview, dest / preview.name)
