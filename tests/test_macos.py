"""Mac setup contracts that do not require desktop consent or model downloads."""
import io
import json
import os
import subprocess
import sys
import threading
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import Mock, patch

from opendive import downloads, macos, models


class MacTests(unittest.TestCase):
    def test_unknown_permission_cannot_start_a_process(self):
        with patch("subprocess.Popen") as start, self.assertRaises(ValueError):
            macos.request("other")
        start.assert_not_called()

    def test_explicit_system_prompt_uses_right_service(self):
        quartz, ax = Mock(), Mock()
        with patch.dict(sys.modules, Quartz=quartz, HIServices=ax), patch("subprocess.Popen") as start:
            macos.request("accessibility")
            ax.AXIsProcessTrustedWithOptions.assert_called_once_with({ax.kAXTrustedCheckOptionPrompt: True})
            self.assertIn("Privacy_Accessibility", start.call_args.args[0][-1])
            macos.request("input")
            quartz.CGRequestListenEventAccess.assert_called_once()
            macos.request("screen")
            quartz.CGRequestScreenCaptureAccess.assert_called_once()

    def test_retina_capture_uses_points_and_resets_on_monitor_change(self):
        quartz, kit = Mock(), Mock()
        quartz.CGMainDisplayID.return_value = 12
        quartz.CGDisplayBounds.return_value.size = Size(1280, 800)
        display = Mock()
        display.displayID.return_value = 12
        content = Mock()
        content.displays.return_value = [display]
        share = kit.SCShareableContent.getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_
        share.side_effect = lambda _desktop, _visible, cb: cb(content, None)
        capture = kit.SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_
        capture.side_effect = lambda _filter, _config, cb: cb("retina", None)
        with patch.dict(sys.modules, Quartz=quartz, ScreenCaptureKit=kit), patch.object(macos, "pixels") as render:
            screen = macos.Display()
            screen.grab()
            screen.grab()
            self.assertEqual(share.call_count, 1)
            self.assertEqual(capture.call_count, 2)
            screen.config.setWidth_.assert_called_once_with(1280)
            screen.config.setHeight_.assert_called_once_with(800)
            screen.config.setShowsCursor_.assert_called_once_with(False)
            render.assert_called_with("retina", (1280, 800))
            quartz.CGMainDisplayID.return_value = 18
            with self.assertRaisesRegex(RuntimeError, "display changed"):
                screen.grab()

    def test_capture_denied_stops_before_returning_a_frame(self):
        with self.assertRaisesRegex(RuntimeError, "Screen Recording"):
            macos._wait(lambda callback: callback(None, "permission denied"))

    def test_review_returns_focus_only_from_the_panel(self):
        kit, quartz = Mock(), Mock()
        quartz.CGDisplayBounds.return_value.size = Size(1280, 800)
        with patch.dict(sys.modules, Quartz=quartz, AppKit=kit):
            display = macos.Display()
            display.owner = Mock()
            pid = kit.NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier
            pid.return_value = 1 + os.getpid()
            display.restore()
            display.owner.activateWithOptions_.assert_not_called()
            pid.return_value = os.getpid()
            display.restore()
            display.owner.activateWithOptions_.assert_called_once_with(0)

    def test_whisper_uses_stdin_and_rejects_silence(self):
        raw = b"\x00\x04" * 16000
        result = subprocess.CompletedProcess([], 0, stdout=b" Test \n folder\n")
        with patch.object(models, "packaged_voice", return_value=True), patch(
                "subprocess.run", return_value=result) as run:
            self.assertEqual(models.transcribe(raw), "Test folder")
            with wave.open(io.BytesIO(run.call_args.kwargs["input"])) as recording:
                self.assertEqual(recording.getframerate(), 16000)
                self.assertEqual(recording.readframes(16000), raw)
            for bad in (b"\x00" * 10000, b"\x01" * 6501, b"", b"\x00" * 960002):
                with self.assertRaises(ValueError):
                    models.transcribe(bad)
            self.assertEqual(run.call_count, 1)

    def test_cpu_override_and_mps_selection(self):
        torch = Mock()
        torch.cuda.is_available.return_value = False
        torch.backends.mps.is_available.return_value = True
        with patch.object(sys, "platform", "darwin"), patch.dict(os.environ, OPENDIVE_DEVICE="auto"):
            self.assertEqual(models.inference_device(torch), "mps")
            os.environ["OPENDIVE_DEVICE"] = "cpu"
            self.assertEqual(models.inference_device(torch), "cpu")
            torch.cuda.is_available.return_value = True
            self.assertEqual(models.inference_device(torch), "cuda")

    def test_model_downloads_are_explicit_and_bounded(self):
        events = [{"digest": "1", "completed": 1, "total": 5}, {"digest": "1", "completed": 5, "total": 5},
                  {"digest": "2", "completed": 2, "total": 2}, {"status": "success"}]
        lines = io.BytesIO(b"".join(json.dumps(e).encode() + b"\n" for e in events))
        with patch.dict(downloads._status, {"state": "idle"}, clear=True), patch.object(
                models, "open_ollama", return_value=lines) as api, patch.object(
                    downloads, "_cancel", threading.Event()):
            with self.assertRaises(ValueError):
                downloads.dispatch({"model": "anything-else"})
            api.assert_not_called()
            downloads._pull("qwen3-vl:2b")
            self.assertEqual(downloads.dispatch({}), dict(state="complete", total=7, completed=7))
            api.assert_called_once_with("pull", {"model": "qwen3-vl:2b", "stream": True}, timeout=180)
            downloads._status["state"] = "running"
            with self.assertRaises(ValueError):
                downloads.dispatch({"model": "qwen3-vl:4b"})
            downloads.dispatch({"cancel": True})
            self.assertTrue(downloads._cancel.is_set())


class Size(SimpleNamespace):
    def __init__(self, width, height):
        super().__init__(width=width, height=height)

    def __iter__(self):
        return iter((self.width, self.height))
