"""Verify that all tasks are achievable and that incomplete plans are rejected."""

import base64
import csv
import io
import json
import unittest
from unittest.mock import patch

from PIL import Image

from opendive import benchmark, interactive, report, sandbox, server
from opendive.workflows import WORKFLOWS


def achievable(state, updates):
    """Construct one legal plan from test expectations, only for fixture checks."""
    actions = []
    for name, verb in (("folders", "folder"), ("notes", "note")):
        if name in updates:
            actions.extend([verb, v] for v in updates[name][len(state[name]) :])
    for i, task in enumerate(updates.get("tasks", [])):
        fresh = i >= len(state["tasks"])
        if fresh:
            actions.append(["task", task["text"]])
        if task["done"] != (not fresh and state["tasks"][i]["done"]):
            actions.append(["complete" if task["done"] else "reopen", task["text"]])
    if "result" in updates:
        actions.append(["calculate", updates["result"]])
    if "wallpaper" in updates:
        actions.append(["wallpaper", updates["wallpaper"]])
    after = sandbox.simulate(state, actions)[-1]["state"] if actions else state
    if "app" in updates and after["app"] != updates["app"]:
        actions.append(
            ["open", updates["app"]] if updates["app"] else ["close", "desktop"]
        )
    return actions


def click(scene, name):
    scene.render()
    left, top, right, bottom = scene.boxes[name]
    return {
        "action": "click",
        "x": round((left + right) * 500 / (scene.size[0] - 1)),
        "y": round((top + bottom) * 500 / (scene.size[1] - 1)),
    }


class WorkflowTests(unittest.TestCase):
    def test_basics_have_legal_solutions(self):
        for i, (_, initial, changes) in enumerate(benchmark.CASES):
            actions = achievable({**sandbox.empty(), **initial}, changes)
            with patch(
                "opendive.models.generate",
                return_value=(json.dumps({"actions": actions}), 1),
            ):
                result = benchmark.evaluate("fixture", "sandbox", i)
            self.assertTrue(result["passed"], result)

    def test_every_request_is_achievable(self):
        self.assertEqual(len(WORKFLOWS), 60)
        self.assertEqual(sum(len(turns) == 3 for _, _, turns in WORKFLOWS), 12)
        for i, (_, initial, turns) in enumerate(WORKFLOWS):
            state = {**sandbox.empty(), **initial}
            responses = []
            for _, changes in turns:
                actions = achievable(state, changes)
                self.assertLessEqual(len(actions), 10)
                state = sandbox.simulate(state, actions)[-1]["state"]
                responses.append((json.dumps({"actions": actions}), 12.5))
            with patch("opendive.models.generate", side_effect=responses):
                result = benchmark.evaluate("fixture", "workflows", i)
            self.assertTrue(result["passed"], result)
            self.assertEqual(result["ms"], 12.5 * len(turns))

    def test_each_turn_is_graded_before_the_next(self):
        with patch(
            "opendive.models.generate",
            return_value=('{"actions":[["open","Notes"]]}', 5),
        ) as m:
            result = benchmark.evaluate("fixture", "workflows", 24)
        self.assertFalse(result["passed"])
        self.assertEqual(m.call_count, 1)
        self.assertNotIn("reverse order", m.call_args.args[1])

    def test_invalid_followup_includes_all_elapsed_time(self):
        with patch(
            "opendive.models.generate",
            side_effect=[
                (
                    '{"actions":[["folder","Alpha"],["folder","Beta"],["open","Notes"]]}',
                    9,
                ),
                ("not json", 5),
            ],
        ):
            row = benchmark.evaluate("fixture", "workflows", 24)
        self.assertEqual(row["failure"], "Invalid response")
        self.assertEqual(row["ms"], 14)
        self.assertEqual(row["turn_ends"], [3])

    def test_inference_problems_are_not_scored(self):
        with (
            patch("opendive.models.generate", side_effect=ValueError("Missing model")),
            self.assertRaisesRegex(ValueError, "Missing model"),
        ):
            benchmark.evaluate("fixture", "workflows", 0)

    def test_all_screens_can_be_solved_within_budget(self):
        for i in range(interactive.COUNT):
            with self.subTest(index=i):
                scene = interactive.Screen(i)
                if scene.kind == "Forms":
                    steps = [
                        "new",
                        "field",
                        {"action": "type", "text": scene.target},
                        "save",
                    ]
                elif scene.kind == "File selection":
                    pos = interactive.FILES[scene.target_tab].index(scene.target)
                    steps = [
                        "tab" + str(scene.target_tab),
                        "row" + str(pos),
                        scene.operation,
                    ]
                elif scene.kind in interactive.CHOICES:
                    steps = [f"choice{j}{v}" for j, v in enumerate(scene.target)] + [
                        "save"
                    ]
                elif scene.kind == "Inbox":
                    steps = [f"mail{scene.target[0]}", "move", f"dest{scene.target[1]}"]
                elif scene.kind == "Supplies":
                    steps = []
                    for j, (have, want) in enumerate(zip(scene.values, scene.target)):
                        steps.extend(
                            [("plus" if want > have else "minus") + str(j)]
                            * abs(have - want)
                        )
                    steps.append("save")
                else:
                    steps = [
                        "option" + str(k) for k in sorted(scene.enabled ^ scene.target)
                    ] + ["save"]
                self.assertLessEqual(len(steps), interactive.LIMIT)
                responses = []
                for step in steps:
                    action = click(scene, step) if isinstance(step, str) else step
                    scene.step(action)
                    responses.append((json.dumps(action), 2))
                self.assertTrue(scene.passed)
                with patch("opendive.models.generate", side_effect=responses) as model:
                    row = benchmark.evaluate("fixture", "interactive", i)
                self.assertTrue(row["passed"], row)
                self.assertEqual(len(model.call_args_list), len(steps))
                pictures = [call.args[2].tobytes() for call in model.call_args_list]
                self.assertEqual(len(set(pictures)), len(steps))
                self.assertEqual(row["ms"], 2 * len(steps))

    def test_incorrect_submissions_are_final(self):
        for i in range(12, interactive.COUNT):
            scene = interactive.Screen(i)
            if scene.kind == "Inbox":
                steps = [
                    f"mail{scene.target[0]}",
                    "move",
                    f"dest{(scene.target[1] + 1) % 4}",
                ]
            else:
                steps = ["save"]
            for name in steps:
                scene.step(click(scene, name))
            self.assertTrue(scene.finished)
            self.assertFalse(scene.passed)
            self.assertTrue(scene.error)

    def test_failed_visual_steps(self):
        with patch(
            "opendive.models.generate",
            return_value=('{"action":"click","x":1,"y":2}', 25),
        ):
            row = benchmark.evaluate("fixture", "interactive", 1)
        self.assertFalse(row["passed"])
        self.assertEqual(row["failure"], "Step limit")
        self.assertEqual(row["ms"], 25 * interactive.LIMIT)
        scene = interactive.Screen(0)
        scene.step(click(scene, "new"))
        scene.step({"action": "type", "text": scene.target})
        scene.step(click(scene, "save"))
        self.assertTrue(scene.finished)
        self.assertFalse(scene.passed)

    def test_published_summary_matches_raw_results(self):
        raw = json.loads(server.REPORT.read_text())
        expected = list(report.summaries(raw))
        self.assertEqual(sum(r["attempted"] for r in expected), len(raw["results"]))
        with server.REPORT.with_name("summary.csv").open(newline="") as file:
            published = list(csv.DictReader(file))
        self.assertEqual(
            published, [{k: str(v) for k, v in row.items()} for row in expected]
        )
        for row in expected:
            failed = sum(
                row[name.lower().replace(" ", "_")] for name in report.FAILURES
            )
            self.assertEqual(row["passed"] + failed, row["attempted"])

    def test_screen_previews_and_bounds(self):
        scene = interactive.Screen(0)
        action = click(scene, "new")
        scene.step(action)
        response = server.dispatch(
            "/api/preview", {"suite": "interactive", "index": 0, "history": [action]}
        )
        image = Image.open(io.BytesIO(base64.b64decode(response["png"])))
        self.assertEqual(image.tobytes(), scene.render().tobytes())
        with self.assertRaises(ValueError):
            benchmark.preview("interactive", 0, [action] * interactive.LIMIT)
        with self.assertRaises(ValueError):
            benchmark.preview("sandbox", 1, [])
        for invalid in (-1, True, interactive.COUNT):
            with self.assertRaises(ValueError):
                benchmark.evaluate("fixture", "interactive", invalid)

    def test_text_only_models_never_receive_screens(self):
        with patch.dict(server.registry, {"fixture": {"vision": False}}):
            for suite in benchmark.VISUAL:
                with self.assertRaises(ValueError):
                    server.dispatch(
                        "/api/evaluate",
                        {"model": "fixture", "suite": suite, "index": 0},
                    )
