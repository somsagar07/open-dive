"""Measure the first native click on a new, disposable Linux display."""

import argparse
import csv
from datetime import datetime, UTC
import os
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

from opendive import benchmark, desktop, models

# Four screens in two layouts. Every paired comparison keeps action speed at Balanced.
SIZE = (1200, 750)
CASES = (
    (("Spring", "Summer", "Autumn", "Winter"), 2, 2),
    (("Travel", "Music", "Art", "Science"), 1, 4),
    (("London", "Oslo", "Tokyo", "Sydney"), 3, 2),
    (("Books", "Photos", "Films", "Podcasts"), 0, 4),
)
FIELDS = (
    "date",
    "model",
    "revision",
    "case",
    "detail",
    "task",
    "target",
    "result",
    "x",
    "y",
    "model_ms",
    "elapsed_ms",
)


def bounds(index, columns):
    x = 78 + (index % columns) * (1060 // columns)
    y = 290 + (index // columns) * 155 if columns == 2 else 340
    return x, y, x + 1060 // columns - 24, y + 115


def attempt(model, idx, detail, probe=None):
    if not os.environ.get("OPEN_DIVE_TEST_DISPLAY") or os.environ[
        "OPEN_DIVE_TEST_DISPLAY"
    ] != os.environ.get("DISPLAY"):
        raise RuntimeError("Native trials require the disposable display launcher.")
    import tkinter as tk
    from opendive import overlay

    names, choice, cols = CASES[idx]
    target = bounds(choice, cols)
    task = f'Click the "{names[choice]}" button.'
    bridge = desktop.Session(model, task, "auto", {"detail": detail})
    result = {}

    class Trial(overlay.Panel):
        def read(self):
            # Use the same PNG decoder, inference thread and queue as a native
            # session. There is no HTTP client or four-second user countdown.
            bridge.send = self.queue.put
            bridge.infer()

        def poll(self):
            if not hasattr(self, "screenboard"):
                self.root.withdraw()
                board = tk.Toplevel(self.root)
                board.geometry(f"{SIZE[0]}x{SIZE[1]}+0+0")
                self.screenboard = tk.Canvas(
                    board, background="#eef1fa", highlightthickness=0
                )
                self.screenboard.pack(fill="both", expand=True)
                self.screenboard.bind("<ButtonRelease-1>", self.clicked)
                board.focus_force()
                self.root.after(200, self.reveal)
                self.root.after(90000, lambda: self.end("timeout"))
            super().poll()

        def reveal(self):
            canvas = self.screenboard
            canvas.create_text(
                80,
                137,
                text="Choose a category",
                font=("DejaVu Sans", 28, "bold"),
                fill="#1d2541",
                anchor="w",
            )
            for j, name in enumerate(names):
                a, b, c, d = bounds(j, cols)
                canvas.create_rectangle(
                    a, b, c, d, fill="white", outline="#8294ce", width=2
                )
                canvas.create_text(
                    (a + c) // 2,
                    (b + d) // 2,
                    text=name,
                    font=("DejaVu Sans", 21),
                    fill="#162048",
                )
            canvas.update_idletasks()
            assert (canvas.winfo_width(), canvas.winfo_height()) == SIZE
            self.start = time.perf_counter()
            self.capture()

        def respond(self, msg):
            if "error" in msg:
                self.failed(None, RuntimeError(msg["error"]), None)
            elif msg.get("proposal", {}).get("action") != "click":
                self.end("invalid response" if "retry" in msg else "no click")
            else:
                super().respond(msg)

        def repair(self, reason):
            self.end("stale screen")

        def pause(self, reason):
            self.end("paused")

        def clicked(self, event):
            x, y = event.x_root, event.y_root
            a, b, c, d = target
            self.end("hit" if a <= x <= c and b <= y <= d else "miss", x, y)

        def end(self, reason, x="", y=""):
            result.update(
                result=reason,
                x=x,
                y=y,
                model_ms=round(bridge.ms, 1),
                elapsed_ms=round(1000 * (time.perf_counter() - self.start), 1),
            )
            self.stop()

        def failed(self, kind, value, tb):
            result["error"] = value
            self.stop()

    def receive(**message):
        if "image" not in message:
            return
        if probe is None:
            bridge.frames.put(message)
        else:
            bridge.send(dict(epoch=message["epoch"], proposal=probe))

    try:
        with patch.object(overlay, "send", receive):
            Trial(task, model, mode="auto", options=bridge.options)
    finally:
        bridge.stopped.set()
    if "error" in result:
        raise result["error"]
    if not result or result["result"] == "timeout":
        raise RuntimeError(
            f"Native trial did not finish for {model} on case {idx + 1}."
        )
    return dict(
        case=idx + 1,
        detail=detail,
        task=task,
        target=" ".join(map(str, target)),
        **result,
    )


def run(args):
    if not sys.platform.startswith("linux"):
        raise SystemExit("The native reaction test needs Linux with Xvfb.")
    with subprocess.Popen(
        [
            args.xvfb,
            "-displayfd",
            "1",
            "-nolisten",
            "tcp",
            "-screen",
            "0",
            "1200x750x24",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    ) as server:
        try:
            number = server.stdout.readline().strip()
            if not number.isdigit() or server.poll() is not None:
                raise RuntimeError("Could not start a new disposable display.")
            env = dict(
                os.environ,
                DISPLAY=":" + number,
                OPEN_DIVE_TEST_DISPLAY=":" + number,
                XAUTHORITY="/dev/null",
            )
            # All Tk and input listener threads must exit before the display closes.
            subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "from benchmarks.reaction import worker, options; worker(options())",
                    *sys.argv[1:],
                ],
                env=env,
                check=True,
            )
        finally:
            server.terminate()


def worker(args):
    # Known clicks exercise the real controller and the grader on each run.
    for x, y, expected in ((268, 670, "hit"), (640, 670, "miss")):
        sample = attempt("probe", 0, "full", dict(action="click", x=x, y=y))
        if sample["result"] != expected or sample["elapsed_ms"] < 700:
            raise RuntimeError(f"Click calibration failed: {sample}")
        print("Calibration", sample, flush=True)
    if args.check:
        return
    available = [
        m
        for m in models.available()
        if m["vision"] and (not args.model or m["id"] in args.model)
    ]
    if not available or (
        args.model and set(args.model) != {m["id"] for m in available}
    ):
        raise ValueError("Choose installed vision models.")
    date = datetime.now(UTC).isoformat()
    with args.out.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for item in available:
            model = item["id"]
            models.unload()
            revision = (
                benchmark.revision(model) if item["provider"] == "Transformers" else ""
            )
            from PIL import Image

            models.generate(
                model,
                "Describe the image.",
                Image.new("RGB", (640, 400), "white"),
                limit=8,
            )
            for idx in range(len(CASES)):
                order = ("fast", "full") if idx % 2 else ("full", "fast")
                for detail in order:
                    row = attempt(model, idx, detail)
                    writer.writerow(
                        dict(date=date, model=model, revision=revision, **row)
                    )
                    output.flush()
                    print(
                        item["name"],
                        idx + 1,
                        detail,
                        row["result"],
                        row["elapsed_ms"],
                        flush=True,
                    )


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--xvfb", default="Xvfb")
    parser.add_argument("--model", action="append")
    parser.add_argument("--out", type=Path, default=Path("reaction.csv"))
    parser.add_argument(
        "--check",
        action="store_true",
        help="Only calibrate the test window with known coordinates.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    run(options())
