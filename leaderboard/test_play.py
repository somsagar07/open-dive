"""Check the public challenge against the real simulated UI and recorded scores."""

from pathlib import Path
import json
import unittest
from opendive import interactive
from leaderboard import play


class ChallengeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(
            (Path(__file__).resolve().parents[1] / "benchmarks/local.json").read_bytes()
        )
        cls.data = play.challenge(cls.report)

    def test_all_twelve_tasks_can_pass_and_a_wrong_submission_loses(self):
        self.assertEqual(self.data["limit"], interactive.LIMIT)
        self.assertEqual(len(self.data["sets"]), 4)
        ids = set()
        for group in self.data["sets"]:
            self.assertEqual(len(group), 3)
            for row in group:
                index = row["index"]
                ids.add(index)
                scene = interactive.Screen(index)
                self.assertEqual(row["task"], scene.request)
                state = row["states"][0]
                self.assertFalse(state["moves"]["save"]["passed"])
                if scene.kind in interactive.CHOICES:
                    buttons = [f"choice{i}{v}" for i, v in enumerate(scene.target)]
                else:
                    buttons = [f"option{i}" for i in (scene.enabled ^ scene.target)]
                for key in buttons:
                    state = row["states"][state["moves"][key]]
                self.assertTrue(state["moves"]["save"]["passed"])
                self.assertLessEqual(len(buttons) + 1, self.data["limit"])
                self.assertEqual(len(row["models"]), 5)
                for model in row["models"]:
                    ref = next(
                        r
                        for r in self.report["results"]
                        if r["suite"] == "interactive"
                        and r["index"] == index
                        and r["model"] == model["id"]
                    )
                    self.assertEqual(ref["passed"], model["passed"])
                    self.assertEqual(len(ref["actions"]), len(model["steps"]))
        self.assertEqual(ids, set(range(8, 20)))

    def test_replay_names_the_missed_field(self):
        model = self.data["sets"][0][0]["models"][0]
        self.assertEqual(model["steps"], ["14:00", "Book"])
        self.assertIn("day", model["error"])
        self.assertNotIn("unset", model["error"])

    def test_builder_rejects_missing_and_wrong_results(self):
        original = self.report["results"]
        row = next(
            x for x in original if x["suite"] == "interactive" and x["index"] == 12
        )
        incomplete = [r for r in original if r is not row]
        for changed in [
            incomplete,
            original + [row],
            incomplete + [dict(row, passed=not row["passed"])],
        ]:
            with self.assertRaises(ValueError):
                play.challenge(dict(self.report, results=changed))
