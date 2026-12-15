"""Score requested state changes without feeding the reference back to the model."""

from . import sandbox
from .project_tasks import COUNT as COUNT, project as project


def edits(before, after):
    """Only appends and task status changes are possible in these three lists."""
    n = len(before["tasks"])
    return {
        "folders": after["folders"][len(before["folders"]) :],
        "notes": after["notes"][len(before["notes"]) :],
        "tasks": after["tasks"][n:],
        "status": [
            [t["text"], t["done"]]
            for prev, t in zip(before["tasks"], after["tasks"])
            if t["done"] != prev["done"]
        ],
        "app": after["app"],
    }


def check(state, changes, actions, *, target_before=None):
    """Grade a transition in the model's own workspace. A bad plan is atomic."""
    if not isinstance(actions, list) or not 1 <= len(actions) <= 10:
        raise ValueError("A project plan must have one to ten commands.")
    try:
        actual = sandbox.simulate(state, actions)[-1]["state"]
    except ValueError as exc:
        return state, dict(passed=False, failure="Invalid action", error=str(exc))
    prior = state if target_before is None else target_before
    expected = edits(prior, {**prior, **changes})
    got = edits(state, actual)
    # Allow equivalent calculator expressions. Preserve the previous calculation
    # and theme when an instruction leaves these fields untouched.
    for key in ("result", "expression", "wallpaper"):
        if key == "expression" and "result" in changes:
            continue
        expected[key] = changes.get(key, state[key])
        got[key] = actual[key]
    diff = {
        k: dict(expected=v, actual=got[k]) for k, v in expected.items() if v != got[k]
    }
    if diff:
        return actual, dict(
            passed=False,
            failure="Wrong state",
            error="Mismatch in " + ", ".join(diff),
            diff=diff,
        )
    return actual, dict(passed=True)


def evaluate(model, case, planner=sandbox.plan, *, progress=None):
    row = dict(
        model=model,
        suite="projects",
        index=case.index,
        group="Marathon" if case.marathon else case.sections[0],
        title=case.title,
        task="\n".join(t for t, _ in case.turns),
        sections=case.sections,
        total=len(case.turns),
        checks=[],
        actions=[],
        timings=[],
        turn_ends=[],
        correct=0,
        prefix=0,
    )
    state = target = case.initial
    for turn, (request, changes) in enumerate(case.turns, 1):
        try:
            actions, ms = planner(model, request, state)
        except ValueError as exc:
            if model == "rules":
                actions, ms = [], 0
                grade = dict(passed=False, failure="Invalid action", error=str(exc))
            elif not hasattr(exc, "elapsed"):
                raise
            else:
                actions, ms = [], exc.elapsed
                grade = dict(
                    passed=False,
                    failure="Invalid response",
                    error=str(exc),
                    reply=exc.reply,
                )
        else:
            state, grade = check(state, changes, actions, target_before=target)
        row["actions"].extend(actions)
        row["turn_ends"].append(len(row["actions"]))
        row["timings"].append(ms)
        row["checks"].append(grade)
        target = {**target, **changes}
        if grade["passed"]:
            row["correct"] += 1
            if "failure" not in row:
                row["prefix"] += 1
        else:
            if "failure" not in row:
                row.update(
                    failure=grade["failure"], error=f"Request {turn}. " + grade["error"]
                )
        if progress:
            progress(dict(calls=turn, limit=row["total"], correct=row["correct"]))
        if not grade["passed"] and not case.marathon:
            break
    row["passed"] = row["correct"] == row["total"]
    row["ms"] = round(sum(row["timings"]), 1)
    return row


def replay(case, plans):
    """Replay stored model outputs. Reject truncated or trailing commands."""
    source = iter(plans)

    def read(model, request, state):
        try:
            entry = next(source)
        except StopIteration:
            raise ValueError("Incomplete project trace.") from None
        if entry is None:
            exc = ValueError("Invalid response")
            exc.elapsed = 0
            exc.reply = ""
            raise exc
        return entry, 0

    row = evaluate("replay", case, read)
    if any(True for _ in source):
        raise ValueError("Commands after the end of a project.")
    return row
