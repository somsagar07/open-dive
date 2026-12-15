"""Reproduce local control measurements on Linux without using a personal desktop."""

import argparse
from contextlib import contextmanager
from datetime import UTC, datetime
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import wave

rows = []


def measure(group, trial, passed, detail, start=None):
    row = dict(group=group, trial=trial, passed=bool(passed), detail=detail)
    if start is not None:
        row["elapsed_ms"] = round(1000 * (time.perf_counter() - start), 1)
    rows.append(row)
    print(group, trial, row["passed"], detail, flush=True)


def desktop_checks():
    # Refuse to touch input devices unless the parent just created this X server.
    if not os.getenv("OPEN_DIVE_TEST_DISPLAY") or os.getenv(
        "OPEN_DIVE_TEST_DISPLAY"
    ) != os.getenv("DISPLAY"):
        raise RuntimeError("Refusing to test native controls on a user display.")
    import tkinter as tk
    from unittest.mock import patch
    from opendive import assistance, control, native, overlay
    from tests.display_check import check_panel, check_modes
    from pynput.mouse import Controller

    check_panel()
    measure(
        "Review",
        "Approve a single edit",
        True,
        "The test field stayed empty until approval. Escape cancelled the next edit.",
    )
    check_modes()
    for label, trial, detail in (
        (
            "Guide",
            "Point without typing",
            "F7 advanced a marker without injecting an input.",
        ),
        (
            "Auto",
            "Reject invalid output",
            "A scripted retry, typed edit and independent completion check finished.",
        ),
        (
            "Takeover",
            "Move the mouse during preview",
            "An actual pointer movement paused an automated edit.",
        ),
        (
            "Steering",
            "Redirect a paused request",
            "The previous epoch's response was discarded after redirect.",
        ),
    ):
        measure(label, trial, True, detail)
    root = tk.Tk()
    root.geometry("800x600+0+0")
    field = tk.Entry(root, font=("Sans", 24))
    field.pack(pady=20)
    root.update()
    field.focus_force()
    root.update()
    screen = native.Screen(root)
    frame = screen.grab()
    window = screen.window()
    stop = threading.Event()
    for pace in assistance.PACE:
        field.delete(0, tk.END)
        start = time.perf_counter()
        native.perform(
            dict(action="type", text="Open Dive"),
            frame.size,
            stop,
            lambda: screen.window() == window,
            pace,
        )
        root.update()
        measure(
            "Action speed",
            pace,
            field.get() == "Open Dive",
            "Nine real keystrokes into a disposable text field.",
            start,
        )
    endpoints = []
    root.bind(
        "<ButtonPress-1>", lambda e: endpoints.append((e.x_root, e.y_root, "down"))
    )
    root.bind(
        "<ButtonRelease-1>", lambda e: endpoints.append((e.x_root, e.y_root, "up"))
    )
    move = dict(action="drag", x=210, y=400, end_x=800, end_y=650)
    start = time.perf_counter()
    native.perform(move, frame.size, stop, lambda: screen.window() == window)
    root.update()
    measure(
        "Drag and drop",
        "Press, move and release",
        endpoints == [(168, 240, "down"), (639, 389, "up")],
        f"Button events at {endpoints}.",
        start,
    )
    old = screen.remember(window)
    other = tk.Toplevel(root)
    other.title("Destination")
    other.geometry("340x200+30+280")
    other.update()
    other.focus_force()
    root.update()
    second = screen.window()
    target = screen.remember(second)
    for name, handle, expected in [("A", old, window), ("B", target, second)]:
        start = time.perf_counter()
        screen.activate(handle)
        root.update()
        measure(
            "Two windows",
            "Focus " + name,
            window[0] != second[0] and screen.window() == expected,
            "Focus returned to the registered window ID.",
            start,
        )
    other.destroy()
    root.configure(bg="#2a2a2a")
    root.update()
    start = time.perf_counter()
    measure(
        "Screen monitoring",
        "Discard a stale target",
        not control.unchanged(frame, screen.grab(), dict(action="click", x=170, y=180)),
        "The display changed after a proposal was prepared.",
        start,
    )
    measure(
        "Window bounds",
        "Reject a drag ending outside the paired window",
        not native.within((1, (80, 120, 400, 400)), move, frame.size),
        "Both endpoints must be inside the active rectangle.",
    )
    for j, (task, hint) in enumerate(
        [
            ("Send the draft", ""),
            ("Find this item", "Delete"),
            ("Inspect an invoice", "Pay now"),
        ]
    ):
        measure(
            "Manual review",
            "Flag risky proposal " + str(j + 1),
            assistance.review_needed(task, hint, dict(action="click")),
            "Checked request and hint without executing a real transaction.",
        )
    stop.set()
    before = Controller().position
    native.perform(dict(action="click", x=0, y=0), frame.size, stop)
    measure(
        "Stop",
        "Cancel before clicking",
        before == Controller().position,
        "Pointer did not move after cancellation.",
    )
    root.destroy()
    screen.close()

    errors = []

    class TestAnswers(overlay.Panel):
        def read(self):
            pass

        def failed(self, kind, value, tb):
            errors.append(value)
            self.stop()

        def poll(self):
            self.root.withdraw()
            self.original = frame
            self.phase = "answer"
            for shape in assistance.SHAPES:
                mark = dict(text="Export this report", shape=shape, x=400, y=600)
                if shape == "line":
                    mark["points"] = [[120, 600], [400, 600], [475, 710]]
                self.annotation = mark
                start = time.perf_counter()
                self.show_answer()
                self.root.update_idletasks()
                visible = len(self.markers) == 2 and self.markers[0].winfo_viewable()
                self.command(
                    {
                        "command": "style",
                        "style": {
                            "color": "blue",
                            "background": "white",
                            "ink": "black",
                        },
                    }
                )
                self.root.update_idletasks()
                visible = (
                    visible
                    and self.options["color"] == "blue"
                    and len(self.markers) == 2
                )
                self.command({"command": "clear"})
                measure(
                    "On-screen drawing",
                    shape,
                    visible and not self.markers,
                    "Rendered a native annotation and note, changed colors, then cleared both.",
                    start,
                )
            self.annotation = dict(text="Export here", x=400, y=600, shape="circle")
            self.command({"command": "review"})
            measure(
                "Guide to action",
                "Switch from Ask to Review",
                self.mode == "review"
                and self.phase == "ready"
                and not self.history
                and not self.options["memory"]
                and "Circle Export" in self.title.cget("text")
                and "Click" in self.title.cget("text"),
                "The target request survived with memory disabled. No input was sent before native Start.",
            )
            self.stop()

    with patch.object(overlay, "send", lambda **kw: None):
        TestAnswers(
            "Circle Export", "Scripted", mode="ask", options={"remember": False}
        )
    if errors:
        raise errors[0]


def private_desktop(binary, folder):
    with subprocess.Popen(
        [binary, "-displayfd", "1", "-nolisten", "tcp", "-screen", "0", "800x600x24"],
        stdout=subprocess.PIPE,
        text=True,
    ) as xvfb:
        try:
            n = xvfb.stdout.readline().strip()
            if not n.isdigit():
                raise RuntimeError("Could not create Xvfb display")
            env = {
                **os.environ,
                "DISPLAY": ":" + n,
                "OPEN_DIVE_TEST_DISPLAY": ":" + n,
                "XAUTHORITY": "/dev/null",
            }
            env.pop("WAYLAND_DISPLAY", None)
            dest = folder / "native.json"
            code = (
                "from tests.measure_controls import desktop_checks,rows; import json,sys; "
                "desktop_checks(); open(sys.argv[1],'w').write(json.dumps(rows))"
            )
            subprocess.run(
                [sys.executable, "-c", code, str(dest)], env=env, check=True, timeout=50
            )
            rows.extend(json.loads(dest.read_text()))
        finally:
            xvfb.terminate()


def synth(binary, text, rate=145):
    import numpy as np

    audio = subprocess.check_output(
        [binary, "-v", "en-us", "-s", str(rate), "--stdout", text]
    )
    with wave.open(io.BytesIO(audio)) as f:
        samples = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2")
        positions = np.arange(0, len(samples) - 1, f.getframerate() / 16000)
        return (
            np.interp(positions, np.arange(len(samples)), samples)
            .astype("<i2")
            .tobytes()
        )


def speech(binary, folder):
    from opendive import models

    models.transcribe(synth(binary, "Test the sound."))
    for text in (
        "Open notes",
        "Open calculator",
        "Pause",
        "Resume",
        "Stop",
        "Stop listening",
    ):
        raw = synth(binary, text)
        start = time.perf_counter()
        result = models.transcribe(raw)
        success = re.sub("[^a-z ]", "", result.lower()).strip() == text.lower()
        measure(
            "Offline speech",
            text,
            success,
            "Whisper heard “" + result + "” from eSpeak NG.",
            start,
        )
    audio = folder / "voice.wav"
    with wave.open(str(audio), "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", ""))
        f.writeframes(
            bytes(16000)
            + synth(
                binary,
                "Open notes, then write a note saying, remember to bring the blue folder to our meeting tomorrow afternoon.",
                132,
            )
            + bytes(96000)
        )
    return audio


@contextmanager
def service():
    from opendive import server

    http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    try:
        yield "http://127.0.0.1:" + str(http.server_port) + "/"
    finally:
        http.shutdown()
        http.server_close()


def browser_checks(audio):
    from playwright.sync_api import sync_playwright
    from opendive import quick

    for i, (label, key) in enumerate(quick.SHORTCUTS[1:], 1):
        valid = (
            quick.matches(i, key, 3, 3)
            and not quick.matches(i, key, 1, 3)
            and not quick.matches(i, key, 3, 3, True)
            and not quick.matches(0, key, 3, 3)
        )
        measure(
            "Shortcut matching",
            label,
            valid,
            "Checked modifiers, disabled state and key repeat in software. No physical Mac shortcut.",
        )
    with service() as url, sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            args=[
                "--use-fake-device-for-media-stream",
                "--use-fake-ui-for-media-stream",
                "--use-file-for-fake-audio-capture=" + str(audio),
            ],
        )
        page = browser.new_page(viewport={"width": 440, "height": 560})
        page.set_default_timeout(25000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url + "#quick")
        page.wait_for_selector("body.quick")
        measure(
            "Quick panel",
            "Compact workspace",
            page.evaluate(
                "document.documentElement.scrollWidth<=innerWidth && document.querySelector('#prompt').getBoundingClientRect().bottom<=innerHeight"
            ),
            "Loaded the 440 × 560 command UI in Chrome.",
        )
        page.goto(url + "#workspace")
        page.set_viewport_size({"width": 1280, "height": 840})
        page.locator("#mode").click()
        page.locator("#sandboxMode").click()
        page.locator("#model").click()
        page.locator("[data-select=rules]").click()
        page.locator("#settings").click()
        page.locator("#preferences").fill("Use Notes for planning.")
        page.locator("[data-pref=pace]").select_option("fast")
        page.locator("[data-pref=paired]").check()
        page.locator("[data-dismiss]").first.click()
        page.reload()
        page.wait_for_selector("#suggestions button")
        page.locator("#settings").click()
        saved = (
            page.locator("#preferences").input_value() == "Use Notes for planning."
            and page.locator("[data-pref=pace]").input_value() == "fast"
            and page.locator("[data-pref=paired]").is_checked()
        )
        measure(
            "Preferences",
            "Reload browser settings",
            saved,
            "Instructions, desktop speed and pairing survived a reload.",
        )
        page.locator("[data-dismiss]").first.click()
        page.evaluate("""() => {
            window.trace=[];
            const watch = () => {
                if(!document.querySelector('#early').hidden && !window.trace.some(x=>x[0]==='early'))
                    window.trace.push(['early',performance.now(),document.querySelector('#app-title').textContent]);
                if(document.querySelector('.bubble.user') && !window.trace.some(x=>x[0]==='final'))
                    window.trace.push(['final',performance.now(),document.querySelector('.bubble.user').textContent]);
            };
            new MutationObserver(watch).observe(document.body,{subtree:true,childList:true,attributes:true});
        }""")
        page.locator("#prompt").focus()
        page.keyboard.press("Control+d")
        page.locator("#listen").click()
        page.locator(".bubble.user").first.wait_for()
        trace = page.evaluate("window.trace")
        page.keyboard.press("Control+d")
        measure(
            "Voice and typing",
            "Switch voice on and off",
            page.locator("#transcript").is_hidden()
            and page.locator("#live").get_attribute("aria-pressed") == "false",
            "Used Ctrl+D twice with a simulated microphone.",
        )
        previews = [r for r in trace if r[0] == "early"]
        finals = [r for r in trace if r[0] == "final"]
        lead = round(finals[0][1] - previews[0][1]) if previews and finals else 0
        measure(
            "Speech preview",
            "Open Notes before the end of speech",
            lead > 0 and previews[0][2] == "Notes",
            f"Notes appeared {lead} ms before final transcription."
            if lead
            else "The partial transcript did not trigger a preview.",
        )
        print("Speech trace", trace, flush=True)
        page.keyboard.press("Escape")
        page.locator("#settings").click()
        page.locator("#forget").click()
        page.locator("[data-dismiss]").first.click()
        page.locator("#prompt").fill("Open Calculator")
        with page.expect_request("**/api/plan") as plan:
            page.locator("#submit").click()
        measure(
            "Forget",
            "Clear recent request history",
            plan.value.post_data_json["options"]["memory"] == [],
            "The next sandbox plan received no previous requests.",
        )
        page.wait_for_selector('#app-title:text-is("Calculator")')
        measure(
            "Voice and typing",
            "Type after speaking",
            page.locator("#app-title").inner_text() == "Calculator",
            "A typed instruction changed the sandbox after voice input.",
        )
        assert not errors, errors
        browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xvfb", default="Xvfb")
    parser.add_argument("--speech", default="espeak-ng")
    parser.add_argument("--out", type=Path, default=Path("controls.json"))
    args = parser.parse_args()
    start = datetime.now(UTC).isoformat()
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        private_desktop(args.xvfb, folder)
        audio = speech(args.speech, folder)
        browser_checks(audio)
    args.out.write_text(
        json.dumps(
            dict(
                version=1,
                created=start,
                platform="Linux · Xvfb, Chrome, eSpeak NG and Whisper Tiny English",
                results=rows,
            ),
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )
    print("Measured", len(rows), "checks,", sum(r["passed"] for r in rows), "passed")


if __name__ == "__main__":
    main()
