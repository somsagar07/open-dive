"""Portable sandbox routines. Imported data never selects a tool or a desktop."""

import re
from . import sandbox

VARIABLE = re.compile(r"{{([a-z][a-z0-9_]{0,23})}}")
VERBS = (
    "open",
    "close",
    "folder",
    "note",
    "task",
    "complete",
    "reopen",
    "calculate",
    "wallpaper",
)


def inspect(routine):
    if not isinstance(routine, dict) or set(routine) != {
        "version",
        "name",
        "request",
        "steps",
    }:
        raise ValueError("Choose an Open Dive routine with a name, request and steps.")
    if type(routine["version"]) is not int or routine["version"] != 1:
        raise ValueError("Unsupported routine version.")
    steps = routine["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= 10:
        raise ValueError("Use 1 to 10 steps in a routine.")
    fields = []

    def template(text, limit):
        value = sandbox.clean(text, limit)
        remainder = VARIABLE.sub("", value)
        if "{{" in remainder or "}}" in remainder:
            raise ValueError(
                "Use {{project}} for an input. Use lowercase letters, numbers and underscores."
            )
        for key in VARIABLE.findall(value):
            if key in ("constructor", "prototype"):
                raise ValueError("Choose a different input name.")
            if key not in fields:
                fields.append(key)
        return value

    output = dict(
        version=1,
        name=sandbox.clean(routine["name"], 70),
        request=template(routine["request"], 800),
        steps=[],
    )
    for n, item in enumerate(steps, 1):
        if not isinstance(item, list) or len(item) != 2 or item[0] not in VERBS:
            raise ValueError(f"Step {n} is not a supported sandbox action.")
        verb, raw = item
        value = template(raw, 300)
        if verb == "close" and value != "desktop":
            raise ValueError(f"Step {n} can only close a sandbox window.")
        if not VARIABLE.search(value) and verb not in ("complete", "reopen"):
            try:
                sandbox.step(sandbox.empty(), [verb, value])
            except ValueError as exc:
                raise ValueError(f"Step {n}. {exc}") from exc
        output["steps"].append([verb, value])
    if len(fields) > 10:
        raise ValueError("Use up to 10 different inputs.")
    return {"routine": output, "fields": fields}


def preview(routine, values, state):
    """Compute every step before offering any changes to the browser."""
    info = inspect(routine)
    if not isinstance(values, dict) or set(values) != set(info["fields"]):
        raise ValueError("Fill in every routine input.")
    replacements = {}
    for field, value in values.items():
        text = sandbox.clean(value, 300)
        if "{{" in text or "}}" in text:
            raise ValueError("Fill in the input with a concrete value.")
        replacements[field] = text

    def expand(text):
        return VARIABLE.sub(lambda m: replacements[m[1]], text)

    request = sandbox.clean(expand(info["routine"]["request"]), 800)
    current = sandbox.check_state(state)
    frames = []
    for n, (verb, value) in enumerate(info["routine"]["steps"], 1):
        try:
            frame = sandbox.step(current, [verb, expand(value)])
        except ValueError as exc:
            raise ValueError(f"Step {n}. {exc}") from exc
        frames.append(frame)
        current = frame["state"]
    return dict(
        request=request,
        frames=frames,
        changed=[k for k in state if state[k] != current[k]],
    )


def differences(expected, actual):
    result = {}
    for key, value in expected.items():
        if key == "expression" and value.replace(" ", "") == actual[key].replace(
            " ", ""
        ):
            continue
        if value != actual[key]:
            result[key] = dict(expected=value, actual=actual[key])
    return result


def judge(model, routine, values):
    """Only a fresh workspace and the expanded request go to the model."""
    start = sandbox.empty()
    reference = preview(routine, values, start)
    expected = reference["frames"][-1]["state"]
    result = dict(
        model=model, request=reference["request"], steps=[], ms=0, passed=False
    )
    try:
        result["steps"], result["ms"] = sandbox.plan(model, reference["request"], start)
        actual = sandbox.simulate(start, result["steps"])[-1]["state"]
    except ValueError as exc:
        result["ms"] = getattr(exc, "elapsed", result["ms"])
        result["error"] = str(exc)[:240]
        actual = start
    result["differences"] = differences(expected, actual)
    result["passed"] = not result["differences"] and "error" not in result
    return result


def starter(name, request, steps, fields, examples):
    routine = dict(version=1, name=name, request=request, steps=steps)
    return dict(
        routine=routine,
        examples=[dict(zip(fields, values, strict=True)) for values in examples],
    )


STARTERS = [
    starter(
        "Project kickoff",
        'Create a folder named "{{project}}", then add a task called "Plan {{project}}", then open Notes.',
        [["folder", "{{project}}"], ["task", "Plan {{project}}"], ["open", "Notes"]],
        ["project"],
        [["Atlas"], ["Spring Fair"], ["Studio 42"], ["Café tour"]],
    ),
    starter(
        "Meeting follow-up",
        'Save the note "Meet {{person}} on {{day}}". Then add the task "Send agenda to {{person}}".',
        [["note", "Meet {{person}} on {{day}}"], ["task", "Send agenda to {{person}}"]],
        ["person", "day"],
        [
            ["Jules", "Friday"],
            ["Priya", "Tuesday"],
            ["Bo Chen", "Monday"],
            ["Ana", "March 4"],
        ],
    ),
    starter(
        "Trip checklist",
        'Add two tasks in order, "Pack {{item}}" and "Check tickets". Mark only the first one done.',
        [
            ["task", "Pack {{item}}"],
            ["task", "Check tickets"],
            ["complete", "Pack {{item}}"],
        ],
        ["item"],
        [["charger"], ["walking shoes"], ["notebook"], ["USB cable"]],
    ),
    starter(
        "Focus session",
        'Set the wallpaper to {{theme}}, save the note "Focus on {{topic}}", then close the window.',
        [
            ["wallpaper", "{{theme}}"],
            ["note", "Focus on {{topic}}"],
            ["close", "desktop"],
        ],
        ["theme", "topic"],
        [
            ["Dawn", "writing"],
            ["Twilight", "planning"],
            ["Sunset", "chapter 3"],
            ["Twilight", "the demo"],
        ],
    ),
    starter(
        "Quick estimate",
        'Save a note saying "{{item}} estimate", then calculate {{count}} * {{rate}} and leave Calculator open.',
        [["note", "{{item}} estimate"], ["calculate", "{{count}} * {{rate}}"]],
        ["item", "count", "rate"],
        [
            ["Printing", "24", "3"],
            ["Badges", "30", "4.5"],
            ["Lunch", "12", "18"],
            ["Pens", "25", "1.25"],
        ],
    ),
    starter(
        "Review queue",
        'Add the task "Review {{draft}}", complete it, add "Check references", then reopen the first task and open Files.',
        [
            ["task", "Review {{draft}}"],
            ["complete", "Review {{draft}}"],
            ["task", "Check references"],
            ["reopen", "Review {{draft}}"],
            ["open", "Files"],
        ],
        ["draft"],
        [["outline"], ["Section A"], ["May report"], ["draft 2"]],
    ),
]
