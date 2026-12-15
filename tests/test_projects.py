"""Run the actual command executor against independent, declarative checkpoints."""

import unittest
from copy import deepcopy
from opendive import sandbox
from tests.test_workflows import achievable


class ProjectTests(unittest.TestCase):
    def setUp(self):
        from opendive import projects

        self.p = projects

    def test_all_projects_have_executable_solutions_without_revealing_future_turns(
        self,
    ):
        for seed in (0, 61):
            titles = set()
            for i in range(self.p.COUNT):
                case = self.p.project(i, seed)
                titles.add(case.title)
                state = case.initial
                plans = []
                for req, goal in case.turns:
                    sandbox.clean(req, 800)
                    actions = achievable(state, goal)
                    self.assertTrue(1 <= len(actions) <= 10, (i, req, actions))
                    state = sandbox.simulate(state, actions)[-1]["state"]
                    plans.append(actions)
                with self.subTest(case=i, seed=seed):
                    row = self.p.replay(case, plans)
                    self.assertTrue(row["passed"], row.get("error"))
                    self.assertEqual(len(row["checks"]), len(case.turns))
                    self.assertEqual(row["correct"], len(case.turns))
                    self.assertGreaterEqual(len(row["actions"]), len(case.turns) * 2)
            self.assertEqual(len(titles), self.p.COUNT)

    def test_reject_damaged_unrelated_fields_and_incomplete_trace(self):
        case = self.p.project(0)
        before = deepcopy(case.initial)
        first = achievable(case.initial, case.turns[0][1])
        with self.assertRaises(ValueError):
            self.p.replay(case, [first])
        row = self.p.replay(case, [[["note", "extra"]] + first])
        self.assertFalse(row["passed"])
        self.assertIn("notes", row["error"])
        self.assertEqual(case.initial, before)
        self.assertEqual(row["prefix"], 0)
        with self.assertRaises(ValueError):
            self.p.replay(case, [[["note", "extra"]], first])

    def test_a_marathon_keeps_going_in_the_actual_state_after_a_failure(self):
        case = self.p.project(self.p.COUNT - 1)
        seen = []

        def play(model, request, state):
            seen.append(deepcopy(state))
            if len(seen) == 1:
                return [["note", "wrong but legal"]], 23
            if len(seen) == 2:
                return [["folder", "not committed"], ["complete", "nonexistent"]], 19
            return [["answer", "skip"]], 2

        row = self.p.evaluate("trial", case, play)
        self.assertEqual(len(seen), 48)
        self.assertEqual(seen[-1]["notes"][-1], "wrong but legal")
        self.assertNotIn("not committed", seen[2]["folders"])
        self.assertEqual(row["correct"], 0)
        self.assertEqual(row["ms"], 134)
        self.assertFalse(row["passed"])
        self.assertEqual(len(row["checks"]), 48)
        self.assertEqual(row["checks"][1]["failure"], "Invalid action")

    def test_stale_data_and_new_seeds(self):
        case = self.p.project(5)
        self.assertNotEqual(case.turns, self.p.project(5, 43).turns)
        self.assertEqual(case.turns, self.p.project(5).turns)
        for invalid in (-1, True, self.p.COUNT):
            with self.assertRaises(ValueError):
                self.p.project(invalid)

    def test_cli_runner_routes_a_fresh_project_to_the_normal_planner(self):
        from opendive import benchmark

        row = benchmark.evaluate("rules", "projects", 2, seed=34)
        self.assertEqual(row["title"], self.p.project(2, 34).title)
        self.assertEqual(row["total"], 4)
        self.assertFalse(row["passed"])
        self.assertEqual(row["failure"], "Invalid action")

    def test_marathon_recovery_can_earn_the_next_checkpoint_without_being_a_full_pass(
        self,
    ):
        case = self.p.project(48)
        state = case.initial
        plans = []
        for request, changes in case.turns:
            commands = achievable(state, changes)
            state = sandbox.simulate(state, commands)[-1]["state"]
            plans.append(commands)
        plans[0].insert(0, ["note", "stray edit"])
        row = self.p.replay(case, plans)
        self.assertEqual(row["correct"], 31)
        self.assertFalse(row["passed"])
        self.assertEqual(row["prefix"], 0)
        self.assertTrue(row["checks"][-1]["passed"])

    def test_equivalent_calculations_and_later_mutation(self):
        state = {
            **sandbox.empty(),
            "expression": "6+1",
            "result": "7",
            "app": "Calculator",
        }
        no_op = [["calculate", "5+2"]]
        self.assertTrue(
            self.p.check(state, {"result": "7", "app": "Calculator"}, no_op)[1][
                "passed"
            ]
        )
        self.assertFalse(self.p.check(state, {"app": "Calculator"}, no_op)[1]["passed"])
        self.assertFalse(
            self.p.check(state, {"app": "Notes"}, [["note", "extra"]])[1]["passed"]
        )
        self.assertTrue(
            self.p.check(state, {"app": "Notes"}, [["open", "Notes"]])[1]["passed"]
        )
