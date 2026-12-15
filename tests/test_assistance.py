import json
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from opendive import assistance as a, control, native, sandbox, server


class AssistanceTests(TestCase):
    def test_settings_are_bounded(self):
        for settings in [
            {"pace": "zero"},
            {"detail": "auto"},
            {"instructions": "x" * 501},
            {"color": ";bad"},
            {"paired": 1},
            {"memory": "hello"},
        ]:
            with self.assertRaises(ValueError):
                a.settings(settings)
        self.assertEqual(a.settings({})["pace"], "balanced")
        self.assertEqual(
            a.settings({"memory": ["one", "two", "three", "four"]})["memory"],
            ["two", "three", "four"],
        )

    def test_task_preferences_and_previous_requests_are_local(self):
        value = a.settings(
            {"instructions": "Prefer the blue folder", "memory": ["Review cards"]}
        )
        with patch(
            "opendive.models.generate",
            return_value=('{"actions":[["open","Tasks"]]}', 1),
        ) as gen:
            sandbox.plan("test", "Now open Tasks", sandbox.empty(), value)
            self.assertIn("Prefer the blue folder", gen.call_args.args[1])
            self.assertIn("Review cards", gen.call_args.args[1])
            sandbox.plan("test", "Another task", sandbox.empty())
            self.assertNotIn("Review cards", gen.call_args.args[1])
        self.assertNotIn("instructions", server.config()["state"])

    def test_answer_is_read_only(self):
        with patch(
            "opendive.models.generate",
            return_value=(json.dumps({"text": "Here", "x": 150, "y": 200}), 4),
        ):
            result = a.answer("fixture", None, "Circle Save", a.settings({}))
        self.assertEqual(result["answer"]["shape"], "circle")
        self.assertNotIn("proposal", result)
        for payload in [
            {"action": "click", "x": 500, "y": 500},
            {"text": "Hi", "x": -1, "y": 0},
            {"text": "Here", "points": [[1, 2]]},
            {"text": "", "x": 1, "y": 2},
        ]:
            with self.assertRaises(ValueError):
                a.validate_answer(payload, "Point to an item")
        self.assertEqual(
            a.validate_answer({"text": "42"}, "What is the total?"), {"text": "42"}
        )

    def test_two_frame_comparison_and_detail(self):
        first = Image.new("RGB", (1600, 800), "red")
        last = Image.new("RGB", (1600, 800), "green")
        pair = a.compare(first, last)
        self.assertEqual(pair.getpixel((0, 0)), (255, 0, 0))
        self.assertEqual(pair.getpixel((pair.width - 1, 0)), (0, 128, 0))
        self.assertLess(a.resize(first, "fast").width, a.resize(first, "full").width)

    def test_only_paired_targets_and_valid_drag_endpoints(self):
        with self.assertRaises(ValueError):
            control.validate({"action": "switch", "target": "C"})
        with patch(
            "opendive.models.generate",
            return_value=('{"action":"switch","target":"B"}', 4),
        ):
            self.assertIn("retry", control.predict("m", None, "switch", []))
            result = control.predict(
                "m",
                None,
                "switch",
                [],
                context={"active": "A", "settings": a.settings({"paired": True})},
            )
            self.assertEqual(result["proposal"]["target"], "B")
        window = (1, (20, 20, 100, 100))
        drag = dict(action="drag", x=30, y=30, end_x=80, end_y=40)
        self.assertTrue(native.within(window, control.validate(drag), (1001, 1001)))
        self.assertFalse(native.within(window, dict(drag, end_x=190), (1001, 1001)))
        with self.assertRaises(ValueError):
            control.validate(dict(drag, end_y=-1))
        self.assertTrue(
            a.review_needed("Open the message", "Send email", {"action": "click"})
        )
        self.assertTrue(a.review_needed("Check", "", {"action": "key", "key": "enter"}))
        self.assertFalse(
            a.review_needed("Find the folder", "Show files", {"action": "click"})
        )
        self.assertTrue(a.review_needed("Buy tickets", "", {"action": "click"}))


class MeasurementTests(TestCase):
    def test_published_coverage_and_success_replay(self):
        from opendive import capabilities as cap

        data = json.loads(
            server.REPORT.with_name("capabilities.json").read_text(encoding="utf-8")
        )
        missing = {
            (m["id"], i)
            for m in data["models"]
            for i in range(cap.COUNT if m["vision"] else cap.TEXT * 4)
        }
        for row in data["results"]:
            model, index = row["model"], row["index"]
            missing.remove((model, index))
            self.assertEqual(row["group"], cap.GROUPS[index // 4])
            self.assertEqual(round(sum(row["timings"]), 1), row["ms"])
            self.assertGreater(row["ms"], 0)
            if not row["passed"]:
                continue
            actions = (
                row["steps"] if index >= cap.TEXT * 4 else [{"actions": row["steps"]}]
            )
            replies = zip(
                (json.dumps(action) for action in actions), row["timings"], strict=True
            )
            with patch("opendive.models.generate", side_effect=replies):
                replay = cap.evaluate(model, index)
            self.assertTrue(replay["passed"], replay)
            self.assertEqual(row["task"], replay["task"])
            self.assertEqual(row["steps"], replay["steps"])
        self.assertFalse(missing)

    def test_no_visual_requests_on_text_models(self):
        from opendive import capabilities as cap

        with patch.dict(server.registry, {"fixture": {"vision": False}}):
            for i in (-1, True, cap.TEXT * 4, cap.COUNT):
                with self.assertRaises(ValueError):
                    server.dispatch(
                        "/api/evaluate",
                        {"model": "fixture", "suite": "capabilities", "index": i},
                    )

    def test_forbid_guessing_after_transfer(self):
        context = {"active": "B", "settings": a.settings({"paired": True})}
        for note in ("", "47", "1234"):
            with patch(
                "opendive.models.generate",
                return_value=('{"action":"type","text":"123"}', 1),
            ):
                got = control.predict(
                    "fixture",
                    None,
                    "Bring the count",
                    [dict(action="switch", target="B", note=note)],
                    context=context,
                )
            self.assertIn("retry", got)

    def test_annotation_commands_are_anchored(self):
        self.assertEqual(a.style_command("Clear my drawings."), {"clear": True})
        self.assertEqual(a.style_command("Set text color to blue"), {"ink": "blue"})
        self.assertEqual(a.style_command("Write a note saying clear my drawings"), {})
        self.assertEqual(a.style_command("Remove my files"), {})


class ViewTests(TestCase):
    def test_hidden_region_never_contributes_to_downsampled_pixels(self):
        opts = a.settings(
            {"view": "trim", "left": 25, "top": 10, "bottom": 20, "right": 5}
        )
        self.assertEqual(opts.get("view"), "trim")
        images = []
        for shade in ("blue", "white"):
            img = Image.new("RGB", (1600, 1000), shade)
            img.paste("red", (400, 180, 960, 740))
            full = a.model_view(img, (1, (200, 100, 1000, 900)), opts)
            self.assertEqual(full.size, img.size)
            self.assertEqual(full.getbbox(), (400, 180, 960, 740))
            self.assertEqual(full.getpixel((400, 180)), (255, 0, 0))
            images.append(a.resize(full, "fast").tobytes())
        self.assertEqual(images[0], images[1])

    def test_invalid_limits_never_widen_to_full_display(self):
        for invalid in (
            {"view": "other"},
            {"view": "trim", "right": True},
            {"view": "trim", "left": -1},
            {"view": "trim", "top": 80, "bottom": 25},
        ):
            with self.assertRaises(ValueError):
                a.settings(invalid)
        for frame in (None, (1, (300, 450, 400, 600)), (4, (50, 50, 20, 30))):
            with self.assertRaises(ValueError):
                a.model_view(
                    Image.new("RGB", (100, 100)), frame, a.settings({"view": "window"})
                )

    def test_visible_area_preserves_native_coordinates(self):
        options = a.settings({"view": "window", "left": 30})
        self.assertEqual(options.get("view"), "window")
        box = a.model_bounds((2, (-50, 40, 200, 120)), (300, 100), options)
        self.assertEqual(box, (0, 40, 200, 100))
        self.assertFalse(
            native.within((2, box), dict(action="click", x=800, y=700), (300, 100))
        )
        self.assertTrue(
            native.within((2, box), dict(action="click", x=300, y=700), (300, 100))
        )
