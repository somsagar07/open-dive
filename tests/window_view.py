"""Measure which pixels leave the native panel, entirely on a fresh Xvfb display."""

from datetime import UTC, datetime
import json, os
from pathlib import Path
from unittest.mock import patch


def run(output):
    if (
        not os.getenv("OPEN_DIVE_TEST_DISPLAY")
        or os.getenv("DISPLAY") != os.environ["OPEN_DIVE_TEST_DISPLAY"]
    ):
        raise RuntimeError("Requires a fresh disposable desktop.")
    import base64, io
    import tkinter as tk
    from PIL import Image
    from opendive import overlay

    cases = []
    for policy in ("window", "trim"):
        frames, errors = [], []

        def receive(**msg):
            if "image" in msg:
                frames.append(msg)

        class View(overlay.Panel):
            def read(self):
                pass

            def failed(self, kind, value, tb):
                errors.append(value)
                self.stop()

            def poll(self):
                self.root.withdraw()
                back = tk.Toplevel(self.root, bg="white")
                back.geometry("800x600+0+0")
                back.update()
                self.target = tk.Toplevel(self.root, bg="red")
                self.target.geometry("400x300+100+100")
                self.target.focus_force()
                self.root.after(120, self.first)

            def first(self):
                self.capture()
                assert len(frames) == 1
                self.phase = "answer"
                self.target.configure(bg="blue")
                self.command({"command": "refresh"})
                self.root.after(440, self.check)

            def check(self):
                assert len(frames) == 2 and frames[-1]["previous"]
                area = (
                    (100, 100, 500, 400) if policy == "window" else (200, 130, 460, 340)
                )
                for name, data, color in (
                    ("initial frame", frames[0]["image"], (255, 0, 0)),
                    ("prior frame in comparison", frames[-1]["previous"], (255, 0, 0)),
                    ("current frame in comparison", frames[-1]["image"], (0, 0, 255)),
                ):
                    image = Image.open(io.BytesIO(base64.b64decode(data))).convert(
                        "RGB"
                    )
                    # The comparison's previous frame is scaled to fit 800 x 520.
                    # Create the expected image independently from fixed coordinates.
                    expected = Image.new("RGB", (800, 600))
                    expected.paste(color, area)
                    expected.thumbnail(image.size, Image.Resampling.LANCZOS)
                    ok = (
                        image.size == expected.size
                        and image.tobytes() == expected.tobytes()
                    )
                    cases.append(
                        dict(
                            view=policy,
                            case=name,
                            passed=ok,
                            width=image.width,
                            height=image.height,
                        )
                    )
                self.mode = "review"
                # The second point is inside the window but outside its trimmed content.
                x = 50 if policy == "window" else 190
                for proposal in (
                    dict(action="click", x=x, y=400),
                    dict(action="drag", x=350, y=400, end_x=x, end_y=400),
                ):
                    self.phase = "thinking"
                    self.interrupt.clear()
                    self.review(proposal)
                    blocked = self.phase == "paused" and self.interrupt.is_set()
                    cases.append(
                        dict(
                            view=policy,
                            case="blocked hidden " + proposal["action"],
                            passed=blocked,
                        )
                    )
                self.stop()

        with patch.object(overlay, "send", receive):
            View(
                "What changed?",
                "Fixture",
                mode="ask",
                options=dict(view=policy, top=10, bottom=20, left=25, right=10),
            )
        if errors:
            raise errors[0]
    print(
        "Window view:",
        sum(r["passed"] for r in cases),
        "of",
        len(cases),
        "frame and input checks passed",
    )
    if len(cases) != 10 or not all(r["passed"] for r in cases):
        raise AssertionError(cases)
    if output:
        Path(output).write_text(
            json.dumps(
                dict(created=datetime.now(UTC).isoformat(), results=cases), indent=2
            )
            + "\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    import argparse, subprocess, sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xvfb", default="Xvfb")
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    with subprocess.Popen(
        [
            args.xvfb,
            "-displayfd",
            "1",
            "-nolisten",
            "tcp",
            "-screen",
            "0",
            "800x600x24",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    ) as xvfb:
        try:
            number = xvfb.stdout.readline().strip()
            if not number.isdigit() or xvfb.poll() is not None:
                raise RuntimeError("Unable to start a private display.")
            env = dict(
                os.environ,
                DISPLAY=":" + number,
                OPEN_DIVE_TEST_DISPLAY=":" + number,
                XAUTHORITY="/dev/null",
            )
            subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import sys;from tests.window_view import run;run(sys.argv[1])",
                    args.out,
                ],
                env=env,
                check=True,
                timeout=25,
            )
        finally:
            xvfb.terminate()
