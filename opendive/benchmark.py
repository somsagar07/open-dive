"""Repeatable desktop evaluations with no real desktop input."""

import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from . import interactive, models, projects, sandbox, screen_runs, targeting, vision
from .workflows import WORKFLOWS, tasks

# Initial state and expected changes are never sent as examples to the planner.
CASES = [
    ("Open Calculator", {}, {"app": "Calculator"}),
    (
        "Make a new folder named Field Notes",
        {},
        {"app": "Files", "folders": ["Field Notes"]},
    ),
    (
        'Save a note saying "Meet at the west gate"',
        {},
        {"app": "Notes", "notes": ["Meet at the west gate"]},
    ),
    ("Set the wallpaper to Twilight", {}, {"wallpaper": "Twilight"}),
    ("Calculate (28 + 12) * 3", {}, {"app": "Calculator", "result": "120"}),
    (
        'Add a task called "Pack charger"',
        {},
        {"app": "Tasks", "tasks": [{"text": "Pack charger", "done": False}]},
    ),
    (
        "Mark the second task as complete",
        {"tasks": [{"text": x, "done": False} for x in ("Sort photos", "Buy milk")]},
        {
            "app": "Tasks",
            "tasks": [
                {"text": "Sort photos", "done": False},
                {"text": "Buy milk", "done": True},
            ],
        },
    ),
    (
        "Create two folders named Design and Research, in that order",
        {},
        {"app": "Files", "folders": ["Design", "Research"]},
    ),
    (
        'Write a note saying "Check schedule", then open Files',
        {},
        {"notes": ["Check schedule"], "app": "Files"},
    ),
    (
        "Switch back to the desktop without changing my notes",
        {"notes": ["Keep this"], "app": "Notes"},
        {"app": ""},
    ),
    (
        'Reopen "Call printer" in my task list.',
        {"tasks": tasks("+Call printer", "+Call client")},
        {"app": "Tasks", "tasks": tasks("Call printer", "+Call client")},
    ),
    (
        'Append a new note that reads exactly "Café déjà vu — 15:45".',
        {"notes": ["Meeting place"]},
        {"app": "Notes", "notes": ["Meeting place", "Café déjà vu — 15:45"]},
    ),
    (
        'Create a folder called "Draft (v2)" next to my other draft.',
        {"folders": ["Draft (v1)"]},
        {"app": "Files", "folders": ["Draft (v1)", "Draft (v2)"]},
    ),
    (
        "Show me the wallpaper settings without changing the wallpaper.",
        {"wallpaper": "Dawn", "app": "Files"},
        {"app": "Appearance"},
    ),
    ("Calculate 42.50 divided by 4.", {}, {"app": "Calculator", "result": "10.625"}),
    (
        'Add the task "Send Q&A" below the completed one.',
        {"tasks": tasks("+Host session")},
        {"app": "Tasks", "tasks": tasks("+Host session", "Send Q&A")},
    ),
    (
        "Mark the last unfinished task done.",
        {"tasks": tasks("Scan", "Label", "+File")},
        {"app": "Tasks", "tasks": tasks("Scan", "+Label", "+File")},
    ),
    (
        'Save two separate notes in order, "Floor 4" and "Room 09".',
        {},
        {"app": "Notes", "notes": ["Floor 4", "Room 09"]},
    ),
    (
        "Go back to the Sunset wallpaper and leave me on the desktop.",
        {"wallpaper": "Twilight", "app": "Notes", "notes": ["Keep this"]},
        {"app": "", "wallpaper": "Sunset"},
    ),
    (
        "Create a folder named after my only note. Leave Files open.",
        {"notes": ["Lake trip"]},
        {"app": "Files", "folders": ["Lake trip"]},
    ),
]
TARGETS = ["Export", "New folder", "Archive", "Rename", "Share", "Open"]
SUITES = {
    "sandbox": len(CASES),
    "workflows": len(WORKFLOWS),
    "vision": len(TARGETS) + len(targeting.CASES),
    "interactive": interactive.COUNT,
}
VISUAL = {"vision", "interactive", "screen-runs"}
EXTENDED = {"projects": projects.COUNT, "screen-runs": screen_runs.COUNT}
VERSION = 2


def screen(index):
    """Draw a synthetic interface and return its target rectangle."""
    if index >= len(TARGETS):
        return targeting.render(index - len(TARGETS))
    from PIL import Image, ImageDraw, ImageFont

    im = Image.new("RGB", (960, 600), "#f4f6fb")
    draw = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 21)
    except OSError:
        font = ImageFont.load_default(size=21)
    draw.rectangle((0, 0, 960, 74), fill="#27304f")
    draw.text((35, 23), "Workspace    /    Documents", font=font, fill="white")
    draw.text((52, 115), "Project files", font=font, fill="#27304f")
    for i, name in enumerate(["Schedule.pdf", "Welcome.txt", "Draft.pdf"]):
        y = 166 + 56 * i
        draw.rectangle((52, y, 908, y + 50), fill="white" if i != 1 else "#dae5ff")
        draw.text((84, y + 12), name, font=font, fill="#27304f")
    box = None
    for i in range(6):
        label = TARGETS[(i + index * 2) % 6]
        x, y = 52 + 296 * (i % 3), 380 + 90 * (i // 3)
        rect = (x, y, x + 264, y + 62)
        draw.rounded_rectangle(rect, 9, fill="#3a50a4")
        draw.text((x + 132, y + 31), label, font=font, fill="white", anchor="mm")
        if label == TARGETS[index]:
            box = rect
    return im, box


def _plans(row, initial, turns):
    state = {**sandbox.empty(), **initial}
    row["task"] = "\n".join(task for task, _ in turns)
    for task, changes in turns:
        actions, ms = sandbox.plan(row["model"], task, state)
        row["timings"].append(ms)
        row["actions"].extend(actions)
        row["turn_ends"].append(len(row["actions"]))
        try:
            actual = sandbox.simulate(state, actions)[-1]["state"]
        except ValueError as exc:
            row.update(failure="Invalid action", error=str(exc))
            return
        expected = {**state, **changes}
        # Equivalent expressions are valid. A later unrelated turn must preserve the expression.
        if "result" in changes:
            expected["expression"] = actual["expression"]
        difference = {k: v for k, v in expected.items() if actual[k] != v}
        if difference:
            row.update(
                failure="Wrong state", error="Expected " + json.dumps(difference)
            )
            return
        state = actual
    row["passed"] = True


def _visual(row):
    index = row["index"]
    if row["suite"] == "vision":
        im, box = screen(index)
        if index < len(TARGETS):
            row.update(group="Toolbar", task=f'Click the "{TARGETS[index]}" button.')
        else:
            row["group"], row["task"] = targeting.CASES[index - len(TARGETS)]
        action, ms = vision.next_action(row["model"], im, row["task"])
        row["actions"].append(action)
        row["timings"].append(ms)
        if action["action"] == "click":
            x, y = vision.pixel(action, im.size)
            row["passed"] = box[0] <= x <= box[2] and box[1] <= y <= box[3]
        if not row["passed"]:
            row.update(failure="Missed target", error="Missed the requested button.")
        return

    scene = interactive.Screen(index)
    row.update(group=scene.kind, task=scene.request)
    for _ in range(interactive.LIMIT):
        action, ms = vision.next_action(
            row["model"], scene.render(), scene.request, row["actions"]
        )
        row["timings"].append(ms)
        row["actions"].append(action)
        scene.step(action)
        if scene.finished:
            row["passed"] = scene.passed
            if not scene.passed:
                row.update(failure="Wrong outcome", error=scene.error)
            return
    row.update(
        failure="Step limit",
        error=f"Task unfinished after {interactive.LIMIT} actions.",
    )


def preview(suite, index, history, *, seed=0):
    """Reconstruct the model input for one visual step without invoking any model."""
    import base64
    import io

    if suite == "screen-runs":
        image = screen_runs.play(index, history, seed)
    elif (
        suite not in VISUAL or type(index) is not int or not 0 <= index < SUITES[suite]
    ):
        raise ValueError("Unknown visual case.")
    elif not isinstance(history, list) or len(history) >= interactive.LIMIT:
        raise ValueError("Invalid step history.")
    elif suite == "vision":
        if history:
            raise ValueError("Targeting has one step.")
        image, _ = screen(index)
    else:
        scene = interactive.Screen(index)
        image = scene.render()
        for item in history:
            if not isinstance(item, dict):
                raise TypeError("Invalid visual step.")
            scene.step(vision.validate(item))
            if scene.finished:
                raise ValueError("Task already ended.")
            image = scene.render()
    out = io.BytesIO()
    image.save(out, "PNG")
    return {"png": base64.b64encode(out.getvalue()).decode("ascii")}


def extended_catalog():
    return {
        "projects": [
            f"{p.sections[0]} · {len(p.turns)} requests"
            if not p.marathon
            else f"Marathon · {len(p.turns)} requests"
            for p in (projects.project(i) for i in range(projects.COUNT))
        ],
        "screen-runs": [
            f"{form[0]} · {n} records"
            for n in screen_runs.LENGTHS
            for form in screen_runs.FORMS
        ],
    }


def evaluate(model, suite, index, *, seed=0, progress=None):
    if suite == "screen-runs":
        return screen_runs.evaluate(model, index, seed, progress=progress)
    if suite == "projects":
        return projects.evaluate(
            model, projects.project(index, seed), progress=progress
        )
    if suite not in SUITES or type(index) is not int or not 0 <= index < SUITES[suite]:
        raise ValueError("Unknown benchmark case.")
    row = {
        "model": model,
        "suite": suite,
        "index": index,
        "passed": False,
        "actions": [],
        "timings": [],
    }
    try:
        if suite in VISUAL:
            _visual(row)
        else:
            if suite == "sandbox":
                request, initial, changes = CASES[index]
                turns = [(request, changes)]
            else:
                row["group"], initial, turns = WORKFLOWS[index]
            row["turn_ends"] = []
            _plans(row, initial, turns)
    except ValueError as exc:
        # Infrastructure errors must stop the run. Only graded model responses count as failures.
        if not hasattr(exc, "elapsed"):
            raise
        row["timings"].append(exc.elapsed)
        row.update(failure="Invalid response", error=str(exc), reply=exc.reply)
    row["ms"] = round(sum(row["timings"]), 1)
    return row


def revision(repo):
    """Expose the checkpoint hash without local paths or user identifiers."""
    import re

    path = models.snapshot(repo)
    if not path:
        return None
    meta = path / ".cache/huggingface/download/config.json.metadata"
    rev = meta.read_text().splitlines()[0] if meta.exists() else path.name
    return rev if re.fullmatch("[0-9a-f]{40}", rev) else None


def run(chosen, suites, output, *, seed=0):
    from importlib.metadata import PackageNotFoundError, version

    try:
        import torch

        device = models.inference_device(torch)
    except ImportError:
        device = "cpu"
    cuda = device == "cuda"
    packages = {}
    for package in ("torch", "transformers", "Pillow"):
        try:
            packages[package] = version(package)
        except PackageNotFoundError:
            pass
    sizes = {**SUITES, **EXTENDED}
    data = {
        "created": datetime.now(UTC).isoformat(),
        "platform": platform.system(),
        "device": torch.cuda.get_device_name()
        if cuda
        else ("Apple Metal" if device == "mps" else "Local host"),
        "packages": packages,
        "models": [dict(m) for m in chosen],
        "version": VERSION,
        "suites": {s: sizes[s] for s in suites},
        "results": [],
    }
    if EXTENDED.keys() & set(suites):
        data.update(seed=seed, endurance_version=1)
    path = Path(output)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    for model in data["models"]:
        hf = model["provider"] == "Transformers"
        if hf:
            model["revision"] = revision(model["id"])
            models.unload()
            if cuda:
                torch.cuda.reset_peak_memory_stats()
            models.generate(model["id"], 'Reply with {"ok": true}', limit=12)
        for suite in suites:
            if suite in VISUAL and not model["vision"]:
                continue
            rows = []
            for index in range(sizes[suite]):
                row = evaluate(model["id"], suite, index, seed=seed)
                rows.append(row)
                data["results"].append(row)
                if hf and cuda:
                    model["peak_allocated_mib"] = round(
                        torch.cuda.max_memory_allocated() / 2**20
                    )
                print(
                    model["name"],
                    suite,
                    index + 1,
                    row.get("failure", "PASS"),
                    row["ms"],
                    flush=True,
                )
                tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
                tmp.replace(path)
            print(
                f"{sum(r['passed'] for r in rows)}/{len(rows)} · median {median(r['ms'] for r in rows)} ms"
            )
