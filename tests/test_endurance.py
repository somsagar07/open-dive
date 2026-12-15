"""Long-run checkpoints and reporting are shared by the CLI, app and site."""

import unittest
from copy import deepcopy
from unittest.mock import patch
from opendive import server, benchmark, projects, screen_runs


class EnduranceTests(unittest.TestCase):
    def test_replay_uses_the_supplied_seed_for_local_runs(self):
        from benchmarks import endurance

        for row in (
            projects.replay(projects.project(3, 42), [[["note", "incorrect"]]]),
            screen_runs.replay(0, [dict(action="done", text="skip")], seed=42),
        ):
            endurance.review(row, seed=42)
            if row["suite"] == "projects":
                with self.assertRaises(ValueError):
                    endurance.review(row)

    def test_trace_verification_rejects_optimistic_grades_missing_steps_and_fake_times(
        self,
    ):
        from benchmarks import endurance

        for row in (
            projects.replay(projects.project(0), [[["open", "Notes"]]]),
            screen_runs.replay(3, [dict(action="done", text="skip")]),
        ):
            endurance.review(row)
            for changes in (
                {"passed": True},
                {"correct": 1},
                {"total": 7},
                {"prefix": 4},
                {"ms": 4},
                {"task": "easier"},
                {"actions": []},
            ):
                with self.subTest(suite=row["suite"], field=next(iter(changes))):
                    with self.assertRaises(ValueError):
                        endurance.review({**row, **changes})
        p = projects.replay(projects.project(48), [[["note", "ignore"]]] * 32)
        corrupt = deepcopy(p)
        corrupt["checks"][-1]["passed"] = True
        with self.assertRaises(ValueError):
            endurance.review(corrupt)

    def test_extended_release_requires_every_case_and_a_matching_model_version(self):
        from benchmarks import endurance

        m = {"id": "fixture", "revision": "a" * 40, "name": "Fixture", "vision": False}
        rows = [
            projects.replay(
                projects.project(i),
                [[["open", "Notes"]]] * (1 if i < 48 else 32 if i == 48 else 48),
            )
            for i in range(50)
        ]
        for row in rows:
            row["model"] = "fixture"
        data = dict(
            version=2,
            endurance_version=1,
            seed=0,
            models=[m],
            results=rows,
            suites={"projects": 50},
        )
        endurance.validate(data, [m])
        for bad in (rows[1:], rows + [rows[0]]):
            with self.assertRaises(ValueError):
                endurance.validate(dict(data, results=bad), [m])
        with self.assertRaises(ValueError):
            endurance.validate(data, [dict(m, revision="b" * 40)])
        with self.assertRaises(ValueError):
            endurance.validate(dict(data, seed=7), [m])

    def test_catalog_and_case_labels_match(self):
        data = server.config()
        for suite, n in [("projects", 50), ("screen-runs", 16)]:
            self.assertEqual(data["suites"].get(suite), n)
            self.assertEqual(len(data["extended"][suite]), n)
        self.assertIn("48", data["extended"]["projects"][-1])
        self.assertIn("20", data["extended"]["screen-runs"][-1])

    def test_model_cannot_be_sent_unregistered_or_unsupported_visual_cases(self):
        for model in ("not registered", "rules"):
            with patch.dict(server.registry, {"rules": {"vision": False}}):
                with self.assertRaises(ValueError):
                    server.dispatch(
                        "/api/evaluate", dict(suite="screen-runs", model=model, index=0)
                    )

    def test_server_uses_selected_seed_in_grading_and_replay(self):
        with patch.dict(server.registry, {"rules": {"vision": False}}):
            data = server.dispatch(
                "/api/evaluate", dict(suite="projects", model="rules", index=2, seed=47)
            )
            self.assertEqual(data["title"], projects.project(2, 47).title)
            default = server.dispatch(
                "/api/preview", dict(suite="screen-runs", index=0, history=[])
            )
            other = server.dispatch(
                "/api/preview", dict(suite="screen-runs", index=0, seed=47, history=[])
            )
            self.assertNotEqual(default, other)

    def test_stream_reports_measured_steps_even_on_a_failed_request(self):
        events = []
        row = benchmark.evaluate("rules", "projects", 48, progress=events.append)
        self.assertEqual([e["calls"] for e in events], list(range(1, 33)))
        self.assertEqual(events[-1]["correct"], row["correct"])
        self.assertFalse(row["passed"])

        def stop(model, frame, request, history):
            return dict(action="done", text="stop"), 12

        screen_runs.evaluate("test", 4, decide=stop, progress=events.append)
        self.assertEqual(events[-1]["calls"], 1)
        self.assertEqual(events[-1]["correct"], 0)

    def test_disconnected_client_cancels_the_next_inference(self):
        def disconnected(event):
            raise BrokenPipeError

        with self.assertRaises(BrokenPipeError):
            benchmark.evaluate("rules", "projects", 49, progress=disconnected)
