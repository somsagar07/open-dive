"""Contracts for portable, sandbox-only routines and model comparisons."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from opendive import server, sandbox


def example():
    return {
        "version": 1,
        "name": "New project",
        "request": "Create a folder named {{project}}, then open Notes",
        "steps": [["folder", "{{project}}"], ["open", "Notes"]],
    }


class RoutineTests(TestCase):
    def run_api(self, path, **data):
        try:
            return server.dispatch("/api/routine/" + path, data)
        except ValueError as exc:
            if "Select an available model" in str(exc) or "Unknown operation" in str(
                exc
            ):
                self.fail("Missing routine operation: " + path)
            raise

    def test_inspection_preserves_placeholders_and_orders_unique_inputs(self):
        obj = example()
        obj["steps"].insert(1, ["task", "Call {{contact}} for {{project}}"])
        info = self.run_api("inspect", routine=obj)
        self.assertEqual(info["fields"], ["project", "contact"])
        self.assertEqual(info["routine"], obj)

    def test_preview_expands_as_data_and_leaves_original_intact(self):
        state = sandbox.empty()
        state["notes"] = ["Unrelated note"]
        saved = deepcopy(state)
        result = self.run_api(
            "preview",
            state=state,
            routine=example(),
            values={"project": "Cafe $5, then open Files"},
        )
        first, last = result["frames"]
        self.assertEqual(first["state"]["folders"], ["Cafe $5, then open Files"])
        self.assertEqual(last["state"]["app"], "Notes")
        self.assertEqual(last["state"]["notes"], ["Unrelated note"])
        self.assertEqual(state, saved)
        self.assertEqual(result["changed"], ["app", "folders"])
        self.assertEqual(
            result["request"],
            "Create a folder named Cafe $5, then open Files, then open Notes",
        )

    def test_bad_final_step_rejects_entire_replay(self):
        state = sandbox.empty()
        obj = example()
        obj["steps"].append(["complete", "Missing"])
        with self.assertRaisesRegex(ValueError, "Step 3"):
            self.run_api(
                "preview", state=state, routine=obj, values={"project": "Atlas"}
            )
        self.assertEqual(state["folders"], [])

    def test_reject_unknown_or_oversized_payloads_before_saving(self):
        for override in [
            {"version": True},
            {"version": 2},
            {"name": ""},
            {"state": sandbox.empty()},
            {"steps": []},
            {"steps": [["open", "Files"]] * 11},
            {"steps": [["click", "15"]]},
            {"steps": [["answer", "secret"]]},
            {"steps": [["open", "Browser"]]},
            {"steps": [["task", "{{bad field}}"]]},
            {"steps": [["task", "{{never"]]},
            {"steps": [["note", 42]]},
            {"steps": [["note", "x" * 301]]},
            {"steps": [["close", "other"]]},
            {"steps": [["folder", "../escape"]]},
            {"steps": [["note", "{{__proto__}}"]]},
            {"steps": [["note", "{{constructor}}"]]},
        ]:
            with self.subTest(override=override), self.assertRaises(ValueError):
                self.run_api("inspect", routine={**example(), **override})

    def test_replay_needs_exact_values_and_checks_resulting_lengths(self):
        for bad in [
            {},
            None,
            {"project": ""},
            {"project": "A", "unused": "B"},
            {"project": "a/b"},
            {"project": "x" * 301},
            {"project": "{{secret}}"},
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.run_api(
                    "preview", routine=example(), state=sandbox.empty(), values=bad
                )

    def test_judge_keeps_personal_state_out_and_accepts_equivalent_plans(self):
        with patch.dict(server.registry, {"rules": {"vision": False}}):
            obj = example()
            obj["steps"].insert(0, ["open", "Files"])
            result = self.run_api(
                "judge",
                routine=obj,
                model="rules",
                values={"project": "Indigo"},
                state={**sandbox.empty(), "notes": ["Private"]},
            )
            self.assertTrue(result["passed"])
            self.assertEqual(result["steps"], [["folder", "Indigo"], ["open", "Notes"]])
            self.assertEqual(result["differences"], {})
            self.assertNotIn("Private", str(result))

    def test_model_cannot_pass_by_finishing_in_right_app_alone(self):
        with patch.dict(server.registry, {"rules": {"vision": False}}):
            result = self.run_api(
                "judge",
                routine={**example(), "request": "Open Notes"},
                model="rules",
                values={"project": "Lakeside"},
            )
        self.assertFalse(result["passed"])
        self.assertEqual(
            result["differences"], {"folders": {"expected": ["Lakeside"], "actual": []}}
        )

    def test_model_sees_the_request_without_the_answer_key(self):
        prompts = []

        def local_generate(model, prompt):
            prompts.append(prompt)
            return '{"actions":[["note","Hello"]]}', 42

        with (
            patch("opendive.models.generate", local_generate),
            patch.dict(server.registry, {"test": {"vision": False}}),
        ):
            result = self.run_api(
                "judge",
                model="test",
                routine={**example(), "steps": [["note", "canary"]]},
                values={"project": "Rose"},
            )
        self.assertFalse(result["passed"])
        self.assertEqual(result["ms"], 42)
        self.assertNotIn("canary", prompts[0])
        self.assertIn("Rose", prompts[0])

    def test_each_starter_has_four_valid_examples_without_side_effects(self):
        starters = server.config().get("routines", [])
        self.assertTrue(len(starters) >= 4)
        for item in starters:
            self.assertEqual(len(item["examples"]), 4)
            for values in item["examples"]:
                report = self.run_api(
                    "preview",
                    routine=item["routine"],
                    state=sandbox.empty(),
                    values=values,
                )
                self.assertTrue(report["changed"])
                self.assertNotIn("{{", report["request"])

    def test_trial_runner_keeps_distinct_inputs_and_scores_all_cases(self):
        import importlib.util

        self.assertIsNotNone(importlib.util.find_spec("benchmarks.routines"))
        from benchmarks.routines import trials

        rows = list(trials("rules"))
        self.assertEqual(len(rows), 24)
        self.assertEqual(len({r["request"] for r in rows}), 24)
        self.assertEqual(len({(r["routine"], r["case"]) for r in rows}), 24)
        self.assertTrue(rows[0]["passed"])
        self.assertEqual(
            rows[0]["request"],
            'Create a folder named "Atlas", then add a task called "Plan Atlas", then open Notes.',
        )
        self.assertTrue(any(not r["passed"] for r in rows))

    def test_ignore_calculation_spacing_but_keep_formula_and_note_content(self):
        obj = dict(
            version=1,
            name="Estimate",
            request="Save a note saying Pay today then calculate 24*3",
            steps=[["note", "Pay today"], ["calculate", "24 * 3"]],
        )
        with patch.dict(server.registry, {"rules": {"vision": False}}):

            def check(task):
                return self.run_api(
                    "judge", routine=dict(obj, request=task), model="rules", values={}
                )

            self.assertTrue(check(obj["request"])["passed"])
            self.assertIn(
                "expression", check(obj["request"].replace("24*3", "72"))["differences"]
            )
            self.assertIn(
                "notes",
                check(obj["request"].replace("Pay today", "Paytoday"))["differences"],
            )
