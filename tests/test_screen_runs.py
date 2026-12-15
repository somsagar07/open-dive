"""Long visual runs require real hit testing and one instruction for the whole queue."""

import unittest, base64, io
from PIL import Image
from opendive import benchmark
from tests.test_workflows import click


class QueueTests(unittest.TestCase):
    def test_extended_csv_keeps_progress_separate_from_pass_rate(self):
        from opendive import report

        row = self.s.replay(0, [dict(action="done", text="stop")])
        data = dict(
            version=2,
            models=[dict(id="replay")],
            suites={"screen-runs": 16},
            results=[row],
        )
        summary = next(report.summaries(data))
        self.assertEqual(summary["stopped_early"], 1)
        self.assertEqual(summary["correct_checkpoints"], 0)
        self.assertEqual(summary["graded_checkpoints"], 0)
        self.assertEqual(summary["possible_checkpoints"], 4)
        self.assertEqual(summary["passed"], 0)

    def test_csv_distinguishes_graded_requests_from_skipped_work(self):
        from opendive import projects, report

        short = projects.replay(projects.project(0), [[["note", "wrong"]]])
        long = projects.replay(projects.project(48), [[["note", "ignored"]]] * 32)
        summary = next(
            report.summaries(
                dict(
                    version=2,
                    suites={"projects": 50},
                    models=[dict(id="replay")],
                    results=[short, long],
                )
            )
        )
        self.assertEqual(summary["graded_checkpoints"], 33)
        self.assertEqual(summary["possible_checkpoints"], 36)
        self.assertEqual(summary["marathon_correct"], 0)
        self.assertEqual(summary["marathon_requests"], 32)

    def setUp(self):
        from opendive import screen_runs

        self.s = screen_runs

    def test_policy_boundaries(self):
        self.assertEqual(self.s.priority("Card", 2, False), ("Billing", "Urgent"))
        self.assertEqual(self.s.priority("Login", 3, True), ("Access", "Urgent"))
        self.assertEqual(self.s.priority("Parcel", 3, False), ("Delivery", "Standard"))
        self.assertEqual(self.s.claim("Rail", 5, 12, 7, 3, 64), ("Travel", "Match"))
        self.assertEqual(self.s.claim("Paper", 2, 20, 5, 1, 45), ("Office", "Over"))
        self.assertEqual(self.s.claim("Lunch", 3, 9, 1, 5, 21), ("Meals", "Under"))

    def test_reference_policy_can_complete_every_queue_through_the_visible_buttons(
        self,
    ):
        for index in range(self.s.COUNT):
            scene = self.s.Queue(index)
            self.assertGreaterEqual(len(scene.rows), 4)
            self.assertTrue(
                all(r != s for j, r in enumerate(scene.rows) for s in scene.rows[:j])
            )
            self.assertNotEqual(self.s.Queue(index, 34).rows, scene.rows)
            actions = []
            for row in scene.rows:
                for name in (*row["target"], "Save"):
                    action = click(scene, name)
                    actions.append(action)
                    scene.step(action)
            self.assertTrue(scene.finished)
            self.assertTrue(all(x["passed"] for x in scene.checks))
            self.assertEqual(len(actions), 3 * len(scene.rows))
            replay = self.s.replay(index, actions)
            self.assertTrue(replay["passed"])
            self.assertEqual(replay["correct"], len(scene.rows))
            self.assertEqual(len(replay["timings"]), len(actions))

    def test_partial_rows_are_not_free_and_incorrect_saves_count_once(self):
        scene = self.s.Queue(0)
        first = scene.rows[0]
        scene.step(click(scene, "Save"))
        self.assertFalse(scene.checks)
        wrong = next(x for x in first["choices"][0] if x != first["target"][0])
        for name in (wrong, first["target"][1], "Save"):
            scene.step(click(scene, name))
        self.assertEqual(len(scene.checks), 1)
        self.assertFalse(scene.checks[0]["passed"])
        self.assertEqual(scene.selected, [None, None])
        self.assertFalse(scene.finished)
        self.assertNotEqual(first, scene.current)

    def test_repeat_loop_and_premature_completion_fail(self):
        miss = {"action": "click", "x": 0, "y": 0}
        result = self.s.replay(0, [miss] * 5)
        self.assertFalse(result["passed"])
        self.assertEqual(result["correct"], 0)
        self.assertEqual(result["failure"], "Stalled")
        for actions in ([miss], [miss] * 6):
            with self.assertRaises(ValueError):
                self.s.replay(0, actions)
        stopped = self.s.replay(0, [dict(action="done", text="finished")])
        self.assertFalse(stopped["passed"])
        self.assertEqual(stopped["failure"], "Stopped early")

    def test_step_budget_survives_repeated_changes_and_preview_validates_history(self):
        scene = self.s.Queue(0)
        a, b = scene.rows[0]["choices"][0][:2]
        actions = [click(scene, name) for name in (a, b)] * (scene.limit // 2)
        self.assertEqual(self.s.replay(0, actions)["failure"], "Step limit")
        first = benchmark.preview("screen-runs", 0, [])
        second = benchmark.preview("screen-runs", 0, actions[:1])
        self.assertNotEqual(first, second)
        self.assertEqual(
            Image.open(io.BytesIO(base64.b64decode(first["png"]))).size, (960, 600)
        )
        for bad in (actions, [dict(action="done", text="stop")], ["xx"]):
            with self.assertRaises(ValueError):
                benchmark.preview("screen-runs", 0, bad)
