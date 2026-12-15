"""Small deterministic evaluations with no real desktop input."""
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
from statistics import median

from . import models, sandbox, vision

# Initial state and expected changes are never sent as examples to the planner.
CASES = [
    ("Open Calculator", {}, dict(app="Calculator")),
    ("Make a new folder named Field Notes", {}, dict(app="Files", folders=["Field Notes"])),
    ('Save a note saying "Meet at the west gate"', {}, dict(app="Notes", notes=["Meet at the west gate"])),
    ("Set the wallpaper to Twilight", {}, dict(wallpaper="Twilight")),
    ("Calculate (28 + 12) * 3", {}, dict(app="Calculator", result="120")),
    ('Add a task called "Pack charger"', {}, dict(app="Tasks", tasks=[dict(text="Pack charger", done=False)])),
    ("Mark the second task as complete", dict(tasks=[dict(text=x, done=False) for x in ("Sort photos","Buy milk")]),
     dict(app="Tasks", tasks=[dict(text="Sort photos", done=False), dict(text="Buy milk", done=True)])),
    ("Create two folders named Design and Research, in that order", {}, dict(app="Files", folders=["Design","Research"])),
    ('Write a note saying "Check schedule", then open Files', {}, dict(notes=["Check schedule"], app="Files")),
    ("Switch back to the desktop without changing my notes", dict(notes=["Keep this"], app="Notes"), dict(app="")),
]
TARGETS = ["Export", "New folder", "Archive", "Rename", "Share", "Open"]
SUITES = {"sandbox": len(CASES), "vision": len(TARGETS)}


def screen(index):
    """Draw synthetic file managers with rotated button placement and fixed hit boxes."""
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


def evaluate(model, suite, index):
    if suite not in SUITES or type(index) is not int or not 0 <= index < SUITES[suite]:
        raise ValueError("Unknown benchmark case.")
    result = dict(model=model, suite=suite, index=index, passed=False, ms=None, actions=[])
    try:
        if suite == "sandbox":
            task, init, changes = CASES[index]
            result["task"] = task
            state = {**sandbox.empty(), **init}
            actions, ms = sandbox.plan(model, task, state)
            result.update(actions=actions, ms=ms)
            actual = sandbox.simulate(state, actions)[-1]["state"].copy()
            expected = {**state, **changes}
            if "result" in changes:
                actual.pop("expression")
                expected.pop("expression")
            result["passed"] = actual == expected
            if not result["passed"]:
                result["error"] = "Expected " + json.dumps({k: v for k,v in expected.items() if actual[k] != v})
        else:
            im, box = screen(index)
            result["task"] = f'Click the "{TARGETS[index]}" button.'
            action, ms = vision.next_action(model, im, result["task"])
            result.update(actions=[action], ms=ms)
            if action["action"] == "click":
                x, y = vision.pixel(action, im.size)
                result["passed"] = box[0] <= x <= box[2] and box[1] <= y <= box[3]
            if not result["passed"]:
                result["error"] = "Missed the requested button."
    except ValueError as exc:
        result.update(error=str(exc), reply=getattr(exc, "reply", ""))
        if hasattr(exc, "elapsed"):
            result["ms"] = exc.elapsed
        if result["ms"] is None:
            raise
    return result


def run(chosen, suites, output):
    try:
        import torch
        device = torch.cuda.get_device_name() if torch.cuda.is_available() else "CPU"
    except ImportError:
        device = "Local host"
    data = dict(created=datetime.now(timezone.utc).isoformat(), platform=platform.system(),
                device=device,
                models=chosen, version=1, results=[])
    for model in chosen:
        for suite in suites:
            if suite == "vision" and not model["vision"]:
                continue
            rows = []
            for index in range(SUITES[suite]):
                row = evaluate(model["id"], suite, index)
                rows.append(row)
                data["results"].append(row)
                print(model["name"], suite, index+1, "PASS" if row["passed"] else "FAIL",
                      row["ms"], row["actions"] or row.get("reply"), flush=True)
                Path(output).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
            print(f'{sum(r["passed"] for r in rows)}/{len(rows)} · median {median(r["ms"] for r in rows)} ms')
