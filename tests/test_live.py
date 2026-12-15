"""Controller, session and platform contracts with no real display access."""
import ctypes
import json
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

from opendive import control, desktop, native, server, vision


class LiveControlTests(unittest.TestCase):
    def predict(self, payload, *args, **kwargs):
        with patch("opendive.models.generate", return_value=(json.dumps(payload), 10)):
            return control.predict("fixture", None, "Test", *args, **kwargs)

    def test_verified_completion_needs_a_separate_model_response(self):
        done = dict(action="done", text="Finished")
        self.assertEqual(self.predict(done, [])["proposal"], done)
        self.assertIn("retry", self.predict(done, [], verify=True))
        check = self.predict(dict(status="retry", note="Field still empty"), [], verify=True)
        self.assertEqual(check["status"], "retry")
        self.assertEqual(check["note"], "Field still empty")

    def test_live_commands_never_expand_benchmark_protocol(self):
        action = dict(action="key", key="select_all")
        with self.assertRaises(ValueError):
            vision.validate(action)
        self.assertEqual(control.validate(action), action)
        for key in ("cmd", "ctrl+w", "delete", "f8", "ctrl+alt+t"):
            self.assertIn("retry", self.predict(dict(action="key", key=key), []))

    def test_no_duplicate_input(self):
        text = dict(action="type", text="Hello")
        key = dict(action="key", key="bold")
        for action in (text, key):
            self.assertIn("retry", self.predict(action, [action]))
        click = dict(action="click", x=10, y=20)
        self.assertIn("retry", self.predict(click, [click], "No visible change."))
        self.assertIn("retry", self.predict(click, [click, click]))

    def test_guard_window_bounds_and_local_change(self):
        frame = Image.new("RGB", (1001, 1001))
        window = (1, (40, 50, 160, 200))
        click = dict(action="click", x=150, y=150)
        self.assertTrue(native.within(window, click, frame.size))
        self.assertFalse(native.within(window, dict(click, x=160), frame.size))
        self.assertFalse(native.within(window, dict(action="scroll"), frame.size, (0, 0)))
        self.assertFalse(native.within(None, click, frame.size))
        after = frame.copy()
        after.paste("white", (145, 145, 155, 155))
        self.assertFalse(control.unchanged(frame, after, click))
        self.assertTrue(control.effect(frame, after).startswith("Screen changed"))
        self.assertTrue(control.effect(frame, frame).startswith("No visible change"))

    def test_session_and_control_validation(self):
        with self.assertRaises(ValueError):
            desktop.start("test", "task", "unlimited")
        with self.assertRaises(ValueError):
            server.dispatch("/api/control", dict(command="click"))
        session = desktop.Session("fixture", "task", "guide")
        session.process = Mock()
        with patch.object(desktop, "_current", session), patch.object(session, "send") as send:
            server.dispatch("/api/control", dict(command="redirect", task="Updated"))
            send.assert_called_once_with(dict(command="redirect", task="Updated"))
            with self.assertRaises(ValueError):
                desktop.steer("redirect", "")
            desktop.status(stop=True)
            with self.assertRaises(ValueError):
                desktop.steer("resume")

    def test_platform_dependencies(self):
        for name in ("darwin", "win32"):
            with patch.object(sys, "platform", name), patch("importlib.util.find_spec", return_value=True):
                self.assertTrue(server.native_available())
        with patch.object(sys, "platform", "linux"), patch.dict("os.environ", WAYLAND_DISPLAY="wayland-0"):
            self.assertFalse(server.native_available())

    def test_writer_reference_and_provider_boundary(self):
        path = server.REPORT.with_name("osworld-writer.json")
        report = json.loads(path.read_text(encoding="utf-8"))
        rows = report["results"]
        self.assertEqual(len(rows), 20)
        self.assertEqual(len({(r["model"], r["id"]) for r in rows}), len(rows))
        self.assertEqual(len({r["model"] for r in rows}), 5)
        self.assertEqual(len({r["id"] for r in rows}), 4)
        for row in rows:
            self.assertEqual(row["before"], 0)
            self.assertIn(row["score"], (0, 1))
            self.assertLessEqual(row["steps"], report["step_limit"])
            self.assertLessEqual(row["repairs"], control.MAX_REPAIRS)
        with patch.dict(server.registry, {"rules": {"vision": False}}):
            with self.assertRaises(ValueError):
                server.dispatch("/api/writer", {"model": "rules"})

    def test_windows_foreground_rectangle(self):
        user = Mock()
        user.GetSystemMetrics.side_effect = (1440, 900)
        user.GetForegroundWindow.return_value = 12345

        def bounds(hwnd, address):
            r = address._obj
            r.left, r.top, r.right, r.bottom = 5, 7, 500, 600
            return True

        user.GetWindowRect.side_effect = bounds
        with patch.object(sys, "platform", "win32"), patch.object(
                ctypes, "windll", SimpleNamespace(user32=user), create=True):
            screen = native.Screen()
            self.assertEqual(screen.size, (1440, 900))
            self.assertEqual(screen.window(), (12345, (5, 7, 500, 600)))

    def test_macos_window_filter_and_permissions(self):
        quartz, appkit, access = Mock(), Mock(), Mock()
        quartz.CGDisplayBounds.return_value.size = SimpleNamespace(width=1440, height=900)
        appkit.NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier.return_value = 42
        quartz.CGWindowListCopyWindowInfo.return_value = [
            {"kCGWindowOwnerPID": 30}, {"kCGWindowOwnerPID": 42, "kCGWindowLayer": 1},
            {"kCGWindowOwnerPID": 42, "kCGWindowLayer": 0, "kCGWindowNumber": 101,
             "kCGWindowBounds": dict(X=2, Y=20, Width=300, Height=200)}]
        with patch.object(sys, "platform", "darwin"), patch.dict(
                sys.modules, Quartz=quartz, AppKit=appkit, HIServices=access):
            quartz.CGPreflightScreenCaptureAccess.return_value = False
            with self.assertRaisesRegex(ValueError, "Recording"):
                native.prepare()
            quartz.CGPreflightScreenCaptureAccess.return_value = True
            access.AXIsProcessTrusted.return_value = False
            native.prepare("guide")
            with self.assertRaisesRegex(ValueError, "Accessibility"):
                native.prepare("auto")
            access.AXIsProcessTrusted.return_value = True
            native.prepare()
            screen = native.Screen()
            self.assertEqual(screen.size, (1440, 900))
            self.assertEqual(screen.window(), (101, (2, 20, 302, 220)))
            quartz.CGWindowListCopyWindowInfo.return_value[-1]["kCGWindowBounds"]["X"] = 1450
            self.assertIsNone(screen.window())
