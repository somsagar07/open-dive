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

from PIL import Image, ImageDraw, ImageTk
from pynput import keyboard, mouse

from . import control, native
from .vision import pixel

BG = "#151822"
MODES = {
    "review": "Review each input here before it is sent.",
    "guide": "Follow the markers yourself. Press F7 after each step. No input is sent.",
    "auto": "Experimental. Allow up to 10 inputs in the focused window. Move the mouse or type to take over. Use a disposable document.",
}


def send(**data):
    print(json.dumps(data), file=sys.__stdout__, flush=True)


def describe(action, size):
    kind = action["action"]
    if kind == "click":
        return f"Click at {pixel(action, size)}"
    if kind == "key":
        return "Key " + action["key"].replace("_", " ")
    if kind == "scroll":
        return "Scroll " + action["direction"]
    return "Type " + repr(action["text"])


class Panel:
    def __init__(self, task, model, mode="review", stream=None):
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
        self.phase, self.epoch, self.steps, self.repairs = "ready", 0, 0, 0
        self.active = self.latest = None
        self.history, self.markers = [], []
        self.suppress_until = 0
        self.listener = keyboard.Listener(on_press=self.key_press)
        self.pointer = mouse.Listener(on_move=self.takeover, on_click=self.takeover, on_scroll=self.takeover)
        for listener in (self.listener, self.pointer):
            listener.start()
            listener.wait()
        self.label(f"OPEN DIVE    /    {mode.upper()}    /    {model}", 10, "#9eacf9")
        self.title = self.label(task, 13)
        self.preview = self.label("", 10)
        self.description = self.label("", 11)
        self.buttons = tk.Frame(self.root, bg=BG)
        self.buttons.pack(fill="x", pady=8)
        self.button("Stop   Esc", self.stop, "#383b47")
        self.allow = self.button("Start " + mode.title() + " in 4 seconds", self.begin, "#5655cf")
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
        self.description.configure(text="Switch to your target app after starting. The screen is sampled locally.\n\n"
                                   + MODES[self.mode] + "\n\nF8 pauses or resumes. Esc stops.")

    def label(self, text, size, color="white"):
        label = tk.Label(self.root, text=text, font=("Sans", size), fg=color, bg=BG,
                         wraplength=500, justify="left")
        label.pack(anchor="w", pady=4)
        return label

    def button(self, text, command, color):
        button = tk.Button(self.buttons, text=text, command=command, bg=color, fg="white",
                           relief="flat", padx=14, pady=8)
        button.pack(side="right", padx=5)
        return button

    def failed(self, kind, value, _):
        send(event=f"Desktop stopped. {value}")
        self.stop()

    def takeover(self, *_):
        if self.mode == "auto" and self.phase in ("thinking", "checking", "pending", "acting", "settling"):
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
        elif key == keyboard.Key.f7 and self.phase == "guiding":
            self.queue.put({"command": "next"})
        else:
            self.takeover()

    def read(self):
        try:
            for line in self.stream:
                reply = json.loads(line)
                if reply.get("stop"):
                    break
                if reply.get("command") in ("pause", "redirect"):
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
            if self.epoch == epoch and not self.cancel.is_set() and not self.interrupt.is_set():
                callback()
        self.root.after(delay, run)

    def poll(self):
        if self.cancel.is_set() or not self.listener.is_alive() or not self.pointer.is_alive():
            if not self.cancel.is_set():
                send(event="Input monitoring stopped. Check desktop permissions and restart Open Dive.")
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
        if cmd == "redirect":
            self.task = msg["task"]
            self.title.configure(text=self.task)
            self.history = []
            self.repairs = 0
            # The web client cannot bypass the initial native start or authorize a new task.
            self.epoch += 1
            self.clear_markers()
            self.phase = "ready"
            self.preview.configure(image="")
            self.describe_mode()
            self.show("Start " + self.mode.title() + " in 4 seconds", self.begin)
            send(event="Task updated. Start the revised task in the panel.", paused=False)
        elif cmd == "pause" and self.phase not in ("ready", "paused"):
            self.pause("Paused. Take over, then press F8 to continue.")
        elif cmd == "resume" and self.phase == "paused":
            self.begin()
        elif cmd == "next" and self.phase == "guiding":
            self.clear_markers()
            self.phase = "settling"
            self.later(300, self.after_action)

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
        self.preview.configure(image="")
        self.description.configure(text=reason)
        self.show("Resume in 4 seconds", self.begin)
        send(event=reason, paused=True)

    def begin(self):
        self.epoch += 1
        self.interrupt.clear()
        self.phase = "switching"
        self.root.withdraw()
        send(event="Switch to the target window. Capturing in 4 seconds.", paused=False)
        self.later(4000, self.capture)

    def sample(self):
        if self.phase in ("thinking", "checking", "settling") and not self.interrupt.is_set():
            if self.screen.window() != self.active:
                self.pause("Focus changed. Return to the original window to resume.")
            else:
                self.latest = self.screen.grab()
                if self.phase != "settling" and not control.unchanged(self.original, self.latest):
                    self.scene_changed = True
        self.root.after(250, self.sample)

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
        image = self.original.copy()
        image.thumbnail((1400, 900), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        image.save(buf, "PNG")
        send(image=base64.b64encode(buf.getvalue()).decode(), history=self.history, epoch=self.epoch,
             feedback=feedback, verify=verify, task=self.task)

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
        if self.scene_changed or not control.unchanged(self.original, self.screen.grab(), action):
            self.repair("Screen changed before input. Reassess.")
        elif "retry" in msg:
            self.repair(msg["retry"])
        elif self.phase == "checking":
            if self.checking_step and msg["status"] == "retry":
                self.capture(self.feedback + " " + msg["note"])
            elif msg["status"] == "retry":
                self.repair(msg["note"])
            else:
                send(event=("Model check passed. " if msg["status"] == "complete" else "Unconfirmed. ") + msg["note"])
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
        self.action = action
        self.summary = describe(action, self.original.size)
        description = self.summary + ("\n" + hint if hint else "")
        if self.mode == "guide":
            self.phase = "guiding"
            self.mark(description + "\nF7   Next     ·     F8   Pause     ·     Esc   Stop")
            send(event="Guide · " + description + " · F7 for the next step")
            return
        if self.mode == "auto":
            self.phase = "pending"
            self.mark(description + "\nF8   Pause     ·     Esc   Stop")
            self.later(700, self.approve)
            return
        self.phase = "review"
        image = self.original.copy()
        image.thumbnail((520, 305))
        if action["action"] == "click":
            x, y = pixel(action, image.size)
            ImageDraw.Draw(image).ellipse((x-9, y-9, x+9, y+9), outline="#ff315c", width=3)
        self.photo = ImageTk.PhotoImage(image)
        self.preview.configure(image=self.photo)
        self.description.configure(text=description)
        self.show("Approve one action", self.approve)
        send(event="Review the proposed action in the native panel.")

    def mark(self, text):
        width, height = self.original.size
        x, y = width//2, 0

        def marker(label, left, top):
            win = tk.Toplevel(self.root)
            win.overrideredirect(True)
            win.attributes("-topmost", True)
            win.configure(bg="#ff315c")
            if label:
                tk.Label(win, text=label, font=("Sans", 11), wraplength=320, justify="left",
                         bg=BG, fg="white", padx=14, pady=10).pack()
                win.update_idletasks()
                w, h = win.winfo_reqwidth(), win.winfo_reqheight()
                left = max(0, min(left - w//2, width - w))
                top = top + 28 if top + 28 + h < height else max(0, top - h - 28)
                win.geometry(f"+{left}+{top}")
            else:
                win.geometry(f"6x6+{max(0,left)}+{max(0,top)}")
            self.markers.append(win)

        if self.action["action"] == "click":
            x, y = pixel(self.action, self.original.size)
            for dx, dy in ((-15, 0), (15, 0), (0, -15), (0, 15)):
                marker("", x+dx-3, y+dy-3)
        marker(text, x, y)

    def clear_markers(self):
        for marker in self.markers:
            marker.destroy()
        self.markers.clear()

    def approve(self):
        if self.mode == "guide" or self.phase not in ("pending", "review"):
            return
        self.allow.configure(state="disabled")
        self.clear_markers()
        if self.mode == "review":
            self.screen.restore()
        self.root.withdraw()
        self.later(350 if self.mode == "review" else 130, self.apply)

    def apply(self):
        if self.cancel.is_set() or self.interrupt.is_set() or self.mode == "guide":
            return
        fresh = self.screen.grab()
        if self.active != self.screen.window() or not native.within(
                self.active, self.action, fresh.size, mouse.Controller().position):
            self.pause("Input was outside the original window or focus changed.")
            return
        if not control.unchanged(self.original, fresh, self.action):
            self.repair("The target changed. No input was sent.")
            return
        self.phase = "acting"
        self.steps += 1
        self.history.append(self.action)
        self.suppress_until = float("inf")
        native.perform(self.action, fresh.size, self.interrupt, lambda: self.screen.window() == self.active)
        self.suppress_until = time.monotonic() + .12
        self.phase = "settling"
        if self.interrupt.is_set():
            return
        send(event=self.summary)
        self.later(650, self.after_action)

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
