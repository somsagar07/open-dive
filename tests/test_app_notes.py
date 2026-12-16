import unittest
from unittest.mock import patch, Mock
from opendive import assistance, desktop, models, sandbox, server


class NotesTests(unittest.TestCase):
    def setUp(self):
        self.notes = {
            "sandbox:Notes": "Write French",
            "mac:org.Text": "Single spaces",
            "x11:Files": "Start with dates",
        }
        self.prefs = {"instructions": "Be brief", "appNotes": self.notes}

    def test_note_selection_is_exact_and_never_puts_the_catalog_in_a_prompt(self):
        opts = assistance.settings(self.prefs)
        self.assertNotIn("Single spaces", assistance.context(opts))
        for key, expected in [
            ("mac:org.Text", "Single spaces"),
            ("x11:Files", "Start with dates"),
            ("mac:org.TextEdit", ""),
            (None, ""),
        ]:
            selected = assistance.for_app(opts, key)
            self.assertNotIn("appNotes", selected)
            text = assistance.context(selected)
            self.assertIn("Be brief", text)
            self.assertIn(expected, text)
            for note in self.notes.values():
                if note != expected:
                    self.assertNotIn(note, text)
        self.assertEqual(opts["appNotes"], self.notes)

    def test_reject_unbounded_notes_or_bare_keys(self):
        for notes in (
            [],
            {"": "note"},
            {"x11:": "name"},
            {"sandbox:Fake": "foo"},
            {"mac:a": "x" * 301},
            {"win:test": "bad\nline"},
            {f"x11:App{i}": "x" for i in range(33)},
        ):
            with self.assertRaises(ValueError):
                assistance.settings(dict(appNotes=notes))

    def test_sandbox_includes_only_current_note_and_never_in_benchmarks(self):
        with (
            patch.dict(server.registry, {"demo": {"vision": True}}),
            patch.object(
                models, "generate", return_value=('{"actions":[["open","Notes"]]}', 1)
            ) as gen,
        ):
            for active in ("Notes", "Tasks", ""):
                server.dispatch(
                    "/api/plan",
                    dict(
                        task="Open Notes",
                        state=dict(sandbox.empty(), app=active),
                        model="demo",
                        options=self.prefs,
                    ),
                )
                prompt = gen.call_args.args[1]
                self.assertEqual("Write French" in prompt, active == "Notes")
                self.assertNotIn("Single spaces", prompt)
            server.dispatch(
                "/api/evaluate",
                dict(model="demo", suite="sandbox", index=0, options=self.prefs),
            )
            self.assertNotIn("Write French", gen.call_args.args[1])

    def test_reselect_on_every_new_desktop_frame(self):
        sess = desktop.Session("demo", "Hello", "review", self.prefs)
        for key in ("mac:org.Text", "x11:Files", None, "sandbox:Notes"):
            context = assistance.context(
                sess.frame_options(dict(options={}, appKey=key))
            )
            self.assertEqual("Single spaces" in context, key == "mac:org.Text")
            self.assertEqual("Start with dates" in context, key == "x11:Files")
            self.assertNotIn("Write French", context)

    def test_x11_identity_uses_class_without_window_title_and_fails_closed(self):
        from opendive.native import Screen

        s = Screen.__new__(Screen)
        s.display = Mock()
        root = s.display.screen.return_value.root
        root.id = 1
        focus = s.display.get_input_focus.return_value.focus
        focus.id = 11
        focus.get_wm_class.return_value = ("instance", "Notebook")
        frame = focus.query_tree.return_value.parent
        frame.id = 7
        frame.get_wm_class.return_value = None
        frame.query_tree.return_value.parent = root
        self.assertEqual(s.app_key((7, (0, 0, 100, 100))), "x11:Notebook")
        self.assertIsNone(s.app_key((8, (0, 0, 100, 100))))
        focus.get_wm_class.side_effect = RuntimeError
        self.assertIsNone(s.app_key((7, (0, 0, 100, 100))))
        focus.get_wm_name.assert_not_called()
