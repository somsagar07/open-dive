import json
import unittest
from unittest.mock import patch

from opendive import benchmark, sandbox, server, vision


class SandboxTests(unittest.TestCase):
    def test_verified_frames_are_independent(self):
        initial = sandbox.empty()
        plan = sandbox.quick_commands('Create a folder named Trip, then open Notes')
        frames = sandbox.simulate(initial, plan)
        self.assertEqual(initial, sandbox.empty())
        self.assertEqual(frames[0]["state"]["app"], "Files")
        self.assertEqual(frames[1]["state"]["app"], "Notes")
        self.assertEqual(frames[1]["state"]["folders"], ["Trip"])

    def test_all_app_commands(self):
        actions = [["task", "Tea"], ["complete", "Tea"], ["note", "Bring lunch"],
                   ["calculate", "(2+12)*3"], ["wallpaper", "Dawn"]]
        state = sandbox.simulate(sandbox.empty(), actions)[-1]["state"]
        self.assertEqual(state, dict(sandbox.empty(), tasks=[{"text":"Tea","done":True}],
                                     notes=["Bring lunch"], expression="(2+12)*3",result="42",wallpaper="Dawn"))

    def test_refuse_unknown_operations(self):
        for command in [["shell", "date"], ["folder", "../a"], ["open", "browser"],
                        ["note", 3], ["note", "A"*400], ["task", "\n"], ["close"]]:
            with self.assertRaises(ValueError):
                sandbox.step(sandbox.empty(), command)

    def test_restrict_calculations(self):
        for expr in ["2**30000", "1/0", "9//4", "2.0.__class__", "print(9)", "1"*400]:
            with self.assertRaises(ValueError):
                sandbox.calculate(expr)

    def test_json_envelope(self):
        self.assertEqual(sandbox.parse_json('```json\n{"ok":true}\n```'), {"ok": True})
        for text in ["oops", "[]", '{}{"action":"test"}']:
            with self.assertRaises(ValueError):
                sandbox.parse_json(text)

    def test_allowlist_registry(self):
        with self.assertRaises(ValueError):
            server.dispatch("/api/plan", {"model":"https://invalid.invalid"})
        with patch.dict(server.registry, {"rules":{"vision":False}}):
            with self.assertRaises(ValueError):
                server.dispatch("/api/desktop", {"model":"rules","task":"click"})


class EvaluationTests(unittest.TestCase):
    def test_unrelated_side_effects_fail(self):
        with patch.object(sandbox, "plan", return_value=([["folder","Stray"],["open","Calculator"]],12)):
            self.assertFalse(benchmark.evaluate("test","sandbox",0)["passed"])

    def test_bad_json_is_a_measured_failure(self):
        with patch("opendive.models.generate", return_value=("not json",50)):
            result = benchmark.evaluate("test","sandbox",0)
            self.assertFalse(result["passed"])
            self.assertEqual(result["ms"],50)

    def test_desktop_action_validation(self):
        for action in [{"action":"key","key":"ctrl+x"},{"action":"click","x":True,"y":1},
                       {"action":"click","x":1001,"y":1},{"action":"type","text":"hello\nthere"}]:
            with self.assertRaises(ValueError):
                vision.validate(action)
        self.assertEqual(vision.pixel({"x":1000,"y":0},(1280,720)), (1279,0))

    def test_targeting(self):
        for index in range(benchmark.SUITES["vision"]):
            image, (x,y,x2,y2) = benchmark.screen(index)
            click = dict(action="click",x=round(500*(x+x2)/image.width), y=round(500*(y+y2)/image.height))
            with patch.object(vision,"next_action",return_value=(click,9)):
                self.assertTrue(benchmark.evaluate("test","vision",index)["passed"])

    def test_reference_report(self):
        if not server.REPORT.exists():
            self.skipTest("No reference report")
        data = json.loads(server.REPORT.read_text())
        self.assertEqual(data["version"], benchmark.VERSION)
        self.assertEqual(data["suites"], benchmark.SUITES)
        expected = {
            (model["id"], suite, index)
            for model in data["models"]
            for suite, count in benchmark.SUITES.items()
            if suite not in benchmark.VISUAL or model["vision"]
            for index in range(count)
        }
        self.assertEqual(len(expected), len(data["results"]))
        for row in data["results"]:
            key = row["model"], row["suite"], row["index"]
            with self.subTest(key=key):
                expected.remove(key)
                self.assertGreater(row["ms"], 0)
                # Feed saved responses through the actual parsers, simulators and scorers.
                if row["suite"] in benchmark.VISUAL:
                    replies = [json.dumps(a) for a in row["actions"]]
                else:
                    start = 0
                    replies = []
                    for end in row["turn_ends"]:
                        replies.append(json.dumps({"actions": row["actions"][start:end]}))
                        start = end
                if "reply" in row:
                    replies.append(row["reply"])
                calls = list(zip(replies, row["timings"], strict=True))
                with patch("opendive.models.generate", side_effect=calls) as model:
                    replay = benchmark.evaluate(*key)
                    self.assertEqual(model.call_count, len(calls))
                    self.assertEqual(replay, row)
        self.assertFalse(expected)


if __name__=="__main__":
    unittest.main()
