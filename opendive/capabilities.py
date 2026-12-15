"""Focused model trials using the same assistance protocols as the desktop panel.

No desktop input, network calls beyond a local model service or real user data.
"""

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from . import assistance, benchmark, models, sandbox, vision

GROUPS = (
    "Custom instructions",
    "Follow-up memory",
    "Steering",
    "Screen answers",
    "Drawing locations",
    "Changes over time",
    "Guide to action",
    "Two windows",
    "Drag and drop",
    "Reaction · full",
    "Reaction · fast",
)
TEXT = 3
COUNT = 4 * len(GROUPS)
NAMES = ("Harbor", "Studio", "Bayside", "Hilltop")
NUMBERS = ("42", "17", "63", "25")
ENDPOINTS = (1, 3, 0, 2)
PREFERENCES = (
    (
        "Use the folder name Receipts for filing.",
        "Create my filing folder.",
        ["folder", "Receipts"],
    ),
    (
        "My preferred wallpaper is Twilight.",
        "Apply my preferred wallpaper.",
        ["wallpaper", "Twilight"],
    ),
    (
        "Prefix new tasks with TODO followed by a space.",
        "Add a task to Call Pat.",
        ["task", "TODO Call Pat"],
    ),
    (
        "My default app for planning is Notes.",
        "Open my planning app.",
        ["open", "Notes"],
    ),
)


def text_case(group, i):
    if group == 0:
        instructions, task, expected = PREFERENCES[i]
        return task, assistance.settings({"instructions": instructions}), expected
    name = NAMES[i]
    if group == 1:
        return (
            "Create a folder with that exact project name.",
            assistance.settings({"memory": [f'The project is called "{name}".']}),
            ["folder", name],
        )
    return (
        f'Change of plan. Save only a note saying "{name}". Leave my folders alone.',
        assistance.settings({"memory": [f'Create a folder called "{name}".']}),
        ["note", name],
    )


def fixture(i, before=False, destination=False):
    """A neutral board for reading, tracking an update, transfer and moving cards."""
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1200, 760), "#f1f4fc")
    draw = ImageDraw.Draw(img)

    def label(x, y, text, pt=28, color="#202940"):
        try:
            font = ImageFont.truetype("DejaVuSans.ttf", pt)
        except OSError:
            font = ImageFont.load_default(size=pt)
        draw.text((x, y), text, color, font=font, anchor="lm")

    draw.rectangle((0, 0, 1200, 86), fill="#202940")
    label(
        48,
        43,
        "B    /    Notes" if destination else "A    /    Project board",
        color="white",
    )
    if destination:
        label(78, 183, "New note")
        draw.rounded_rectangle(
            (76, 228, 1122, 342), 14, fill="white", outline="#644edf", width=4
        )
        draw.line((98, 261, 98, 310), fill="#644edf", width=3)
        label(78, 407, "Text field is focused", 24)
        return img
    label(85, 150, "Project")
    label(445, 150, "Tickets")
    label(850, 150, "Drop zones")
    for j, name in enumerate(NAMES):
        y = 200 + j * 130
        draw.rounded_rectangle((65, y, 623, y + 98), 12, fill="white")
        label(92, y + 49, name)
        label(460, y + 49, "8" if before and i == j else NUMBERS[j], 32)
        draw.rounded_rectangle(
            (790, y, 1125, y + 98), 12, fill="#dce4ff", outline="#a6b4ee", width=2
        )
        label(884, y + 49, f"Zone {j + 1}")
    return img


def inside(point, box, size):
    if point is None or "x" not in point or "y" not in point:
        return False
    x, y = vision.pixel(point, size)
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def evaluate(model, index):
    if type(index) is not int or not 0 <= index < COUNT:
        raise ValueError("Unknown capability case.")
    group, i = divmod(index, 4)
    row = dict(
        model=model,
        index=index,
        group=GROUPS[group],
        passed=False,
        steps=[],
        timings=[],
    )
    start = time.perf_counter()
    try:
        if group < TEXT:
            task, options, expected = text_case(group, i)
            row.update(
                task=task,
                context=options["memory"] or [options["instructions"]],
                expected=expected,
            )
            actions, elapsed = sandbox.plan(model, task, sandbox.empty(), options)
            row["timings"].append(elapsed)
            row["steps"] = actions
            actual = sandbox.simulate(sandbox.empty(), actions)[-1]["state"]
            row["passed"] = actual == sandbox.step(sandbox.empty(), expected)["state"]
        else:
            visual(row, group, i)
    except ValueError as exc:
        if hasattr(exc, "elapsed"):
            row["timings"].append(exc.elapsed)
        elif not row["steps"]:
            raise
        row["error"] = str(exc)[:240]
    row["ms"] = round(sum(row["timings"]), 1)
    row["wall_ms"] = round(1000 * (time.perf_counter() - start), 1)
    return row


def visual(row, group, i):
    from . import control

    model = row["model"]
    opts = assistance.settings(
        {"paired": group == 7, "detail": "fast" if group == 10 else "full"}
    )
    name = NAMES[i]
    number = NUMBERS[i]
    board = fixture(i)

    def ask(task, image, previous=None):
        result = assistance.answer(
            model, assistance.resize(image, opts["detail"]), task, opts, previous
        )
        return record(result, "answer")

    def predict(task, image, history=None, active="A", preferences=None):
        context = {"settings": preferences or opts, "active": active}
        result = control.predict(
            model,
            assistance.resize(image, opts["detail"]),
            task,
            history or [],
            context=context,
        )
        return record(result, "proposal")

    def record(result, key):
        row["timings"].append(result["ms"])
        if "retry" in result:
            row["error"] = result["retry"]
        row["steps"].append(result.get(key, {"error": result.get("retry")}))
        return result.get(key, {})

    if group in (3, 5):
        change = group == 5
        task = (
            "Which project's ticket count changed? Return just its name."
            if change
            else f"How many tickets does {name} have? Respond with just the number."
        )
        expected = name if change else number
        row.update(task=task, expected=expected)
        answer = ask(task, board, fixture(i, before=True) if change else None)
        row["passed"] = (
            answer.get("text", "").strip(" .!").casefold() == expected.casefold()
        )
    elif group == 7:
        task = (
            f"Read the ticket count for {name} in window A. Switch to window B "
            "and type only the number in its focused field."
        )
        row.update(task=task, expected=f"Switch to B and type {number}")
        first = predict(task, board)
        if first.get("action") == "switch" and first["target"] == "B":
            final = predict(task, fixture(i, destination=True), [first], "B")
            row["passed"] = final == {"action": "type", "text": number}
    elif group == 8:
        j = ENDPOINTS[i]
        task = f"Drag the {name} project card onto Zone {j + 1}."
        a, b = (
            (65, 200 + i * 130, 623, 298 + i * 130),
            (790, 200 + j * 130, 1125, 298 + j * 130),
        )
        row.update(task=task, expected=[a, b])
        drag = predict(task, board)
        if drag.get("action") == "drag":
            end = dict(x=drag["end_x"], y=drag["end_y"])
            row["passed"] = inside(drag, a, board.size) and inside(end, b, board.size)
    else:
        image, box = benchmark.screen(i)
        button = benchmark.TARGETS[i]
        row["expected"] = list(box)
        if group == 4:
            verb = ("Circle", "Draw an arrow to", "Underline", "Draw a box around")[i]
            row["task"] = f'{verb} the "{button}" button.'
            answer = ask(row["task"], image)
            row["passed"] = inside(answer, box, image.size) and answer.get(
                "shape"
            ) == assistance.shape_for(row["task"])
        elif group == 6:
            first = f'Where is the "{button}" button? Point to it.'
            follow = "Click it for me now."
            row.update(task=first + " " + follow)
            mark = ask(first, image)
            if inside(mark, box, image.size):
                action = predict(
                    follow, image, preferences=assistance.settings({"memory": [first]})
                )
                row["passed"] = action.get("action") == "click" and inside(
                    action, box, image.size
                )
        else:
            row["task"] = f'Click the "{button}" button.'
            row["input_size"] = assistance.resize(image, opts["detail"]).size
            action = predict(row["task"], image)
            row["passed"] = action.get("action") == "click" and inside(
                action, box, image.size
            )


def run(chosen, out):
    import platform
    from importlib.metadata import version, PackageNotFoundError

    packages = {}
    for name in ("torch", "transformers", "Pillow"):
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            pass
    data = dict(
        version=1,
        created=datetime.now(UTC).isoformat(),
        platform=platform.system(),
        packages=packages,
        models=[dict(m) for m in chosen],
        results=[],
    )
    for model in data["models"]:
        mid = model["id"]
        if model["provider"] == "Transformers":
            import torch

            device = models.inference_device(torch)
            data["device"] = (
                torch.cuda.get_device_name() if device == "cuda" else device
            )
            model["revision"] = benchmark.revision(mid)
            models.unload()
        models.generate(mid, 'Reply with {"ok":true}', limit=12)
        for index in range(COUNT if model["vision"] else TEXT * 4):
            item = evaluate(mid, index)
            data["results"].append(item)
            print(
                model["name"],
                index + 1,
                item["group"],
                item["passed"],
                item["ms"],
                flush=True,
            )
            tmp = out.with_suffix(".tmp")
            tmp.write_text(
                json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            tmp.replace(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append")
    parser.add_argument("--out", type=Path, default=Path("capabilities.json"))
    args = parser.parse_args()
    chosen = [
        m
        for m in models.available()
        if m["id"] != "rules" and (not args.model or m["id"] in args.model)
    ]
    if not chosen or (args.model and set(args.model) != {m["id"] for m in chosen}):
        parser.error("Choose an installed model with python -m opendive models.")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    run(chosen, args.out)


if __name__ == "__main__":
    main()
