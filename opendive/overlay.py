"""Desktop session on the Tk main thread. Only the native panel starts capture."""

import base64
import io
import json
import os
import queue
import sys
import threading
import time
import tkinter as tk

# Some X11 drivers print warnings to stdout. Reserve the original stream for JSON.
if __name__ == "__main__":
    sys.stdout = sys.stderr

from PIL import ImageChops, ImageDraw, ImageTk
from pynput import keyboard, mouse

from . import assistance, control, native
from .vision import pixel

BG = "#151822"
MODES = {
    "ask": "Ask about the screen, point, circle, draw a line or explain a change. F7 compares the next frame. No input is sent.",
    "review": "Review each input here before it is sent.",
    "guide": "Follow the markers yourself. Press F7 after each step. No input is sent.",
    "auto": "Experimental. Allow up to 10 inputs in the focused window. Move the mouse or type to take over. Use a disposable document.",
}


def send(**data):
    print(json.dumps(data), file=sys.__stdout__, flush=True)


def describe(action, size):
    kind = action["action"]
    if kind == "switch":
        return (
            "Switch to paired window "
            + action["target"]
            + (" · " + action["note"] if action.get("note") else "")
        )
    if kind == "drag":
        end = pixel(dict(x=action["end_x"], y=action["end_y"]), size)
        return f"Drag from {pixel(action, size)} to {end}"
    if kind == "click":
        return f"Click at {pixel(action, size)}"
    if kind == "key":
        return "Key " + action["key"].replace("_", " ")
    if kind == "scroll":
        return "Scroll " + action["direction"]
    return "Type " + repr(action["text"])


def encode(image):
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


class Panel:
    def __init__(self, task, model, mode="review", stream=None, options=None):
        native.prepare(mode)
        self.root = tk.Tk()
        self.root.title("Open Dive · " + mode.title())
        self.root.configure(bg=BG, padx=22, pady=18)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self.stop)
        self.root.report_callback_exception = self.failed
        self.screen = native.Screen(self.root)
        self.cancel = threading.Event()
        self.interrupt = threading.Event()
        self.queue = queue.Queue()
        self.mode, self.task, self.stream = mode, task, stream
        self.options = assistance.settings(options)
        if mode in ("ask", "guide"):
            # Read-only sessions must never activate a second app.
            self.options["paired"] = False
        self.review_point = False
        self.pace = assistance.PACE[self.options["pace"]]
        self.windows, self.slot = {}, "A"
        self.previous = self.annotation = None
        self.phase, self.epoch, self.steps, self.repairs = "ready", 0, 0, 0
        self.active = self.latest = None
        self.history, self.markers = [], []
        self.suppress_until = 0
        self.listener = keyboard.Listener(on_press=self.key_press)
        self.pointer = mouse.Listener(
            on_move=self.takeover, on_click=self.takeover, on_scroll=self.takeover
        )
        for listener in (self.listener, self.pointer):
            listener.start()
            listener.wait()
        self.model = model
        self.heading = self.label(
            f"OPEN DIVE    /    {mode.upper()}    /    {model}", 10, "#9eacf9"
        )
        self.title = self.label(task, 13)
        self.preview = self.label("", 10)
        self.description = self.label("", 11)
        self.buttons = tk.Frame(self.root, bg=BG)
        self.buttons.pack(fill="x", pady=8)
        self.button("Stop   Esc", self.stop, "#383b47")
        self.allow = self.button(
            "Start " + mode.title() + " in 4 seconds", self.begin, "#5655cf"
        )
        if mode in ("guide", "ask"):
            self.handoff = self.button("Review inputs", self.to_review, "#383b47")
        self.root.geometry("+%d+24" % max(0, self.root.winfo_screenwidth() // 2 - 265))
        self.describe_mode()
        send(event="Review the task and start screen capture in the desktop panel.")
        threading.Thread(target=self.read, daemon=True).start()
        self.root.after(50, self.poll)
        self.root.after(250, self.sample)
        self.root.mainloop()
        self.cancel.set()
        for listener in (self.listener, self.pointer):
            listener.stop()
        self.screen.close()

    def describe_mode(self):
        pairing = (
            "Start in window A. You will be prompted to pair B."
            if self.options["paired"] and not self.windows
            else "Switch to your target app after starting."
        )
        self.description.configure(
            text=pairing
            + " The screen is sampled locally.\n\n"
            + {
                "full": "",
                "window": "Model view · active window only\n",
                "trim": "Model view · active window with margins\n",
            }[self.options["view"]]
            + MODES[self.mode]
            + "\n\nF8 pauses or resumes. Esc stops."
        )

    def label(self, text, size, color="white"):
        label = tk.Label(
            self.root,
            text=text,
            font=("Sans", size),
            fg=color,
            bg=BG,
            wraplength=500,
            justify="left",
        )
        label.pack(anchor="w", pady=4)
        return label

    def button(self, text, command, color):
        button = tk.Button(
            self.buttons,
            text=text,
            command=command,
            bg=color,
            fg="white",
            relief="flat",
            padx=14,
            pady=8,
        )
        button.pack(side="right", padx=5)
        return button

    def failed(self, kind, value, _):
        send(event=f"Desktop stopped. {value}")
        self.stop()

    def takeover(self, *_):
        if self.mode == "auto" and self.phase in (
            "thinking",
            "checking",
            "pending",
            "acting",
            "settling",
        ):
            if not self.interrupt.is_set() and time.monotonic() >= self.suppress_until:
                self.interrupt.set()
                self.queue.put({"command": "pause"})

    def key_press(self, key):
        if key == keyboard.Key.esc:
            self.cancel.set()
            self.interrupt.set()
        elif key == keyboard.Key.f8:
            self.interrupt.set()
            self.queue.put({"command": "resume" if self.phase == "paused" else "pause"})
        elif key == keyboard.Key.f7 and self.phase in ("guiding", "answer", "watching"):
            self.queue.put(
                {"command": "next" if self.phase == "guiding" else "refresh"}
            )
        elif key == keyboard.Key.f6 and self.mode in ("ask", "guide"):
            self.interrupt.set()
            self.queue.put({"command": "review"})
        else:
            self.takeover()

    def read(self):
        try:
            for line in self.stream:
                reply = json.loads(line)
                if reply.get("stop"):
                    break
                if reply.get("command") in ("pause", "redirect", "forget", "review"):
                    self.interrupt.set()
                self.queue.put(reply)
        finally:
            self.cancel.set()
            self.interrupt.set()

    def stop(self):
        self.cancel.set()
        self.interrupt.set()
        for timer in self.root.tk.call("after", "info"):
            self.root.after_cancel(timer)
        self.root.destroy()

    def later(self, delay, callback):
        # Pause, redirection and stop invalidate delayed inputs and in-flight predictions.
        epoch = self.epoch

        def run():
            if (
                self.epoch == epoch
                and not self.cancel.is_set()
                and not self.interrupt.is_set()
            ):
                callback()

        self.root.after(delay, run)

    def poll(self):
        if (
            self.cancel.is_set()
            or not self.listener.is_alive()
            or not self.pointer.is_alive()
        ):
            if not self.cancel.is_set():
                send(
                    event="Input monitoring stopped. Check desktop permissions and restart Open Dive."
                )
            self.stop()
            return
        while not self.queue.empty():
            msg = self.queue.get_nowait()
            if "command" in msg:
                self.command(msg)
            elif msg["epoch"] == self.epoch and not self.interrupt.is_set():
                self.respond(msg)
            if self.cancel.is_set():
                return
        self.root.after(50, self.poll)

    def command(self, msg):
        cmd = msg["command"]
        if cmd == "clear" or msg.get("style", {}).get("clear"):
            self.clear_markers()
            self.annotation = None
            send(event="Annotations cleared.")
            return
        if cmd == "style":
            values = dict(self.options, **msg["style"])
            if values["ink"] == values["background"]:
                send(event="Choose contrasting text and background colors.")
                return
            self.options = assistance.settings(values)
            if self.phase == "answer" and self.annotation:
                self.show_answer()
            return
        if cmd == "refresh" and self.phase in ("answer", "watching"):
            self.clear_markers()
            self.previous = self.visible
            self.phase = "switching"
            self.later(280, self.capture)
            return
        if cmd == "forget":
            self.options["memory"] = []
            self.options["remember"] = False
            self.previous = self.annotation = None
            self.history = []
            self.pause("Session context cleared. Start again to continue.")
            return
        if cmd == "review":
            if self.mode in ("ask", "guide"):
                self.to_review()
            else:
                self.pause(
                    "Already in a control mode. Review the target before resuming."
                )
            return
        if cmd == "redirect":
            if self.options["remember"]:
                self.options["memory"] = (self.options["memory"] + [self.task])[-3:]
            self.task = msg["task"]
            self.review_point = False
            self.prepare_start()
            send(
                event="Task updated. Start the revised task in the panel.", paused=False
            )
        elif cmd == "pause" and self.phase not in ("ready", "paused"):
            self.pause("Paused. Take over, then press F8 to continue.")
        elif cmd == "resume" and self.phase == "paused":
            self.begin()
        elif cmd == "next" and self.phase == "guiding":
            self.clear_markers()
            self.phase = "settling"
            self.later(300, self.after_action)

    def request(self):
        if self.review_point:
            return "Click the control identified in this request. " + self.task
        return self.task

    def prepare_start(self):
        # A changed task or control mode always requires a fresh native Start.
        self.previous = self.annotation = None
        self.title.configure(text=self.request())
        self.history = []
        self.repairs = 0
        self.epoch += 1
        self.clear_markers()
        self.phase = "ready"
        self.preview.configure(image="")
        self.describe_mode()
        self.show("Start " + self.mode.title() + " in 4 seconds", self.begin)

    def to_review(self):
        if self.mode not in ("ask", "guide"):
            return
        try:
            native.prepare("review")
        except (ValueError, RuntimeError) as exc:
            self.pause(str(exc))
            return
        self.review_point = self.mode == "ask" and "x" in (self.annotation or {})
        self.mode = "review"
        self.root.title("Open Dive · Review")
        self.heading.configure(text=f"OPEN DIVE    /    REVIEW    /    {self.model}")
        self.handoff.destroy()
        self.prepare_start()
        send(
            event="Review enabled. Verify the task and target before starting.",
            mode=self.mode,
            paused=False,
        )

    def show(self, text, command):
        self.allow.configure(text=text, state="normal", command=command)
        self.root.deiconify()
        self.root.lift()

    def pause(self, reason):
        self.epoch += 1
        self.phase = "paused"
        self.interrupt.set()
        self.clear_markers()
        self.latest = None
        self.previous = self.annotation = None
        self.preview.configure(image="")
        self.description.configure(text=reason)
        self.show("Resume in 4 seconds", self.begin)
        send(event=reason, paused=True)

    def begin(self):
        if len(self.windows) == 1:
            self.windows.clear()
        self.epoch += 1
        self.interrupt.clear()
        self.phase = "switching"
        self.root.withdraw()
        send(event="Switch to the target window. Capturing in 4 seconds.", paused=False)
        self.later(
            4000,
            self.pair if self.options["paired"] and not self.windows else self.capture,
        )

    def pair(self):
        first = self.screen.window()
        if not first:
            self.pause("Choose a visible first window.")
            return
        self.windows["A"] = (first, self.screen.remember(first))
        self.description.configure(
            text="Window A selected. Start the second countdown, then focus window B."
        )
        self.phase = "pairing"
        self.show("Choose B in 4 seconds", self.choose_second)
        send(event="Window A selected. Use the native panel to choose B.")

    def choose_second(self):
        self.root.withdraw()
        self.phase = "switching"
        self.later(4000, self.pair_second)

    def pair_second(self):
        second = self.screen.window()
        if not second or second[0] == self.windows["A"][0][0]:
            self.windows.clear()
            self.pause("Choose two different windows. Resume to pair again.")
            return
        self.windows["B"] = (second, self.screen.remember(second))
        self.active = self.windows["A"][0]
        self.screen.activate(self.windows["A"][1])
        send(event="Two windows paired for this task. Returning to A.")
        self.later(600, self.capture)

    def sample(self):
        if self.phase == "watching" and not self.interrupt.is_set():
            if self.screen.window() != self.active:
                self.pause("Focus changed while watching.")
            elif time.monotonic() >= self.watch_deadline:
                self.pause("No change detected in 60 seconds.")
            elif not control.unchanged(self.original, self.screen.grab()):
                self.previous = self.visible
                self.capture()
        if (
            self.phase in ("thinking", "checking", "settling")
            and not self.interrupt.is_set()
        ):
            if self.screen.window() != self.active:
                self.pause("Focus changed. Return to the original window to resume.")
            else:
                self.latest = self.screen.grab()
                if self.phase != "settling" and not control.unchanged(
                    self.original, self.latest
                ):
                    self.scene_changed = True
        self.root.after(140 if self.options["detail"] == "fast" else 250, self.sample)

    def capture(self, feedback="", verify=False):
        if self.cancel.is_set() or self.interrupt.is_set():
            return
        window = self.screen.window()
        if not window or (self.active and window[0] != self.active[0]):
            self.pause("Focus changed. Return to the original window to resume.")
            return
        self.active = window
        self.checking_step = verify and bool(feedback)
        self.feedback = feedback
        self.phase = "checking" if verify else "thinking"
        self.epoch += 1
        self.scene_changed = False
        self.original = self.latest = self.screen.grab()
        app_key = self.screen.app_key(window)
        if self.screen.window() != window:
            self.pause("The active window changed during capture. No frame sent.")
            return
        self.visible = assistance.model_view(self.original, window, self.options)
        if (
            self.mode == "ask"
            and self.previous is None
            and self.task.lower().startswith(("watch ", "when "))
        ):
            self.phase = "watching"
            self.watch_deadline = time.monotonic() + 60
            send(
                event="Watching for a screen change for up to 60 seconds. F7 to compare now."
            )
            return
        image = assistance.resize(self.visible, self.options["detail"])
        prev = (
            encode(assistance.resize(self.previous, "fast"))
            if self.previous is not None and self.mode == "ask"
            else None
        )
        send(
            image=encode(image),
            appKey=app_key,
            history=self.history,
            epoch=self.epoch,
            previous=prev,
            feedback=feedback,
            verify=verify,
            task=self.request(),
            options=self.options,
            ask=self.mode == "ask",
            active=self.slot if len(self.windows) == 2 else None,
        )

    def repair(self, reason):
        if self.repairs >= control.MAX_REPAIRS:
            send(event="Stopped after two retries. " + reason)
            self.stop()
            return
        self.repairs += 1
        send(event=f"Rechecking the screen ({self.repairs}/2). " + reason)
        self.later(250, lambda: self.capture(reason))

    def respond(self, msg):
        if "error" in msg:
            send(event="Model error. " + msg["error"])
            self.stop()
            return
        if self.screen.window() != self.active:
            self.pause("Focus changed. Return to the original window to resume.")
            return
        action = msg.get("proposal")
        if self.scene_changed or not control.unchanged(
            self.original, self.screen.grab(), action
        ):
            self.repair("Screen changed before input. Reassess.")
        elif "retry" in msg:
            self.repair(msg["retry"])
        elif self.mode == "ask":
            self.phase = "answer"
            self.annotation = assistance.validate_answer(msg["answer"], self.task)
            self.show_answer()
            send(event="Answer · " + self.annotation["text"])
        elif self.phase == "checking":
            if self.checking_step and msg["status"] == "retry":
                self.capture(self.feedback + " " + msg["note"])
            elif msg["status"] == "retry":
                self.repair(msg["note"])
            else:
                send(
                    event=(
                        "Model check passed. "
                        if msg["status"] == "complete"
                        else "Unconfirmed. "
                    )
                    + msg["note"]
                )
                self.stop()
        elif action["action"] == "done":
            send(event="Checking the result on a fresh screen…")
            self.capture(verify=True)
        elif action["action"] == "blocked":
            send(event="Could not finish. " + action["text"])
            self.stop()
        elif self.steps >= control.MAX_STEPS:
            send(event="Reached 10 steps. Start another session to continue.")
            self.stop()
        else:
            self.review(control.validate(action), msg.get("hint", ""))

    def review(self, action, hint=""):
        if self.options["view"] != "full" and action["action"] in ("click", "drag"):
            box = assistance.model_bounds(self.active, self.original.size, self.options)
            if not native.within((self.active[0], box), action, self.original.size):
                self.pause("Target outside the model view. No input sent.")
                return
        self.action = action
        self.summary = describe(action, self.original.size)
        description = self.summary + ("\n" + hint if hint else "")
        if self.mode == "guide":
            self.phase = "guiding"
            self.mark(
                description + "\nF7   Next     ·     F8   Pause     ·     Esc   Stop"
            )
            send(event="Guide · " + description + " · F7 for the next step")
            return
        if (
            self.mode == "auto"
            and not assistance.review_needed(self.task, hint, action)
            and not (self.windows and action["action"] == "type")
        ):
            self.phase = "pending"
            self.mark(description + "\nF8   Pause     ·     Esc   Stop")
            self.later(self.pace[0], self.approve)
            return
        self.phase = "review"
        image = self.original.copy()
        image.thumbnail((520, 305))
        if action["action"] == "click":
            x, y = pixel(action, image.size)
            ImageDraw.Draw(image).ellipse(
                (x - 9, y - 9, x + 9, y + 9), outline="#ff315c", width=3
            )
        elif action["action"] == "drag":
            end = pixel(dict(x=action["end_x"], y=action["end_y"]), image.size)
            ImageDraw.Draw(image).line(
                (pixel(action, image.size), end), fill="#ff315c", width=4
            )
            description += "\nThe line shows the drag path."
        if self.mode == "auto":
            description = "Manual review required.\n" + description
        self.photo = ImageTk.PhotoImage(image)
        self.preview.configure(image=self.photo)
        self.description.configure(text=description)
        self.show("Approve one action", self.approve)
        send(event="Review the proposed action in the native panel.")

    def show_answer(self):
        self.clear_markers()
        self.action = dict(action="answer")
        self.mark(
            self.annotation["text"]
            + "\nF7   Compare again    ·    F6   Review inputs    ·    Esc   Stop",
            self.annotation,
        )

    def mark(self, text, annotation=None):
        width, height = self.original.size
        x, y = width // 2, 0

        def marker(label, left, top):
            win = tk.Toplevel(self.root)
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            win.configure(bg=assistance.COLORS[self.options["color"]])
            if label:
                tk.Label(
                    win,
                    text=label,
                    font=("Sans", 11),
                    wraplength=320,
                    justify="left",
                    bg=assistance.COLORS[self.options["background"]],
                    fg=assistance.COLORS[self.options["ink"]],
                    padx=14,
                    pady=10,
                ).pack(side="left")
                if annotation:
                    tk.Button(
                        win,
                        text="×",
                        command=lambda: self.command({"command": "clear"}),
                        padx=7,
                    ).pack(side="right", fill="y")
                win.update_idletasks()
                w, h = win.winfo_reqwidth(), win.winfo_reqheight()
                left = max(0, min(left - w // 2, width - w))
                top = top + 28 if top + 28 + h < height else max(0, top - h - 28)
                win.geometry(f"+{left}+{top}")
            else:
                win.geometry(f"6x6+{max(0, left)}+{max(0, top)}")
            self.markers.append(win)

        if annotation and "x" in annotation:
            x, y = pixel(annotation, self.original.size)
            drawn = assistance.paint(self.original, annotation, self.options["color"])
            bounds = ImageChops.difference(self.original, drawn).getbbox()
            if bounds:
                win = tk.Toplevel(self.root)
                win.overrideredirect(True)
                win.attributes("-topmost", True)
                win.photo = ImageTk.PhotoImage(drawn.crop(bounds))
                tk.Label(
                    win, image=win.photo, borderwidth=0, highlightthickness=0
                ).pack()
                win.geometry(f"+{bounds[0]}+{bounds[1]}")
                self.markers.append(win)
        elif self.action["action"] == "click":
            x, y = pixel(self.action, self.original.size)
            for dx, dy in ((-15, 0), (15, 0), (0, -15), (0, 15)):
                marker("", x + dx - 3, y + dy - 3)
        marker(text, x, y)

    def clear_markers(self):
        for marker in self.markers:
            marker.destroy()
        self.markers.clear()

    def approve(self):
        if self.mode in ("guide", "ask") or self.phase not in ("pending", "review"):
            return
        self.allow.configure(state="disabled")
        self.clear_markers()
        reviewing = self.phase == "review"
        if reviewing:
            self.screen.restore()
        self.root.withdraw()
        self.later(350 if reviewing else 130, self.apply)

    def apply(self):
        if (
            self.cancel.is_set()
            or self.interrupt.is_set()
            or self.mode in ("guide", "ask")
        ):
            return
        fresh = self.screen.grab()
        if self.options["view"] != "full":
            box = assistance.model_bounds(self.active, fresh.size, self.options)
            if not native.within(
                (self.active[0], box),
                self.action,
                fresh.size,
                mouse.Controller().position,
            ):
                self.pause("Input outside the model view. No input sent.")
                return
        if self.active != self.screen.window() or not native.within(
            self.active, self.action, fresh.size, mouse.Controller().position
        ):
            self.pause("Input was outside the original window or focus changed.")
            return
        if not control.unchanged(self.original, fresh, self.action):
            self.repair("The target changed. No input was sent.")
            return
        self.phase = "acting"
        self.steps += 1
        self.history.append(self.action)
        if self.action["action"] == "switch":
            self.slot = self.action["target"]
            self.active, handle = self.windows[self.slot]
            self.screen.activate(handle)
            self.phase = "settling"
            send(event=self.summary)
            self.later(600, self.capture)
            return
        self.suppress_until = float("inf")
        native.perform(
            self.action,
            fresh.size,
            self.interrupt,
            lambda: self.screen.window() == self.active,
            self.options["pace"],
        )
        self.suppress_until = time.monotonic() + 0.12
        self.phase = "settling"
        if self.interrupt.is_set():
            return
        send(event=self.summary)
        self.later(self.pace[3], self.after_action)

    def after_action(self):
        if self.mode == "guide":
            self.steps += 1
            self.history.append(self.action)
        self.allow.configure(state="normal")
        if self.screen.window() != self.active:
            self.pause("Focus changed. Return to the original window to resume.")
            return
        feedback = control.effect(self.original, self.screen.grab())
        if feedback.startswith("No visible"):
            send(event=feedback)
        self.capture(feedback, verify=True)


def main():
    with os.fdopen(os.dup(0), "rb", buffering=0) as stream:
        try:
            Panel(**json.loads(stream.readline()), stream=stream)
        except Exception as exc:
            send(event=f"Desktop unavailable. {str(exc)[:220]}")


if __name__ == "__main__":
    main()
