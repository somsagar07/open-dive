"""Native review window. Screens and approvals stay on this machine."""
import base64
import io
import json
import queue
import select
import sys
import threading
import tkinter as tk

# Some X11 drivers print warnings to stdout. Reserve the original stream for JSON.
if __name__ == "__main__":
    sys.stdout = sys.stderr

from PIL import Image, ImageChops, ImageDraw, ImageGrab, ImageStat, ImageTk
from pynput import keyboard, mouse
from Xlib import display

from .vision import pixel, validate

BG = "#151822"


def send(**data):
    print(json.dumps(data), file=sys.__stdout__, flush=True)


def unchanged(before, after, action):
    if before.size != after.size:
        return False
    diff = ImageChops.difference(before, after).convert("L")
    if ImageStat.Stat(diff).mean[0] > 2:
        return False
    if action["action"] == "click":
        x, y = pixel(action, after.size)
        if ImageStat.Stat(diff.crop((x-30, y-30, x+30, y+30))).mean[0] > 4:
            return False
    return True


def perform(action, size, stop):
    action = validate(action)
    pointer = mouse.Controller()
    keys = keyboard.Controller()
    if stop.is_set():
        return
    if action["action"] == "click":
        pointer.position = pixel(action, size)
        if not stop.wait(.1):
            pointer.click(mouse.Button.left)
    elif action["action"] == "type":
        for ch in action["text"]:
            if stop.is_set():
                break
            keys.type(ch)
    elif action["action"] == "key":
        keys.tap(getattr(keyboard.Key, action["key"]))
    elif action["action"] == "scroll":
        pointer.scroll(0, 3 if action["direction"] == "up" else -3)


class Panel:
    def __init__(self, task, model):
        self.root = tk.Tk()
        self.root.title("Open Dive · Desktop review")
        self.root.configure(bg=BG, padx=22, pady=18)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self.stop)
        self.root.report_callback_exception = self.failed
        self.display = display.Display()
        self.cancel = threading.Event()
        self.queue = queue.Queue()
        self.history = []
        self.listener = keyboard.Listener(on_press=self.key_press)
        self.listener.start()
        self.listener.wait()
        send(event="Review the task and start screen capture in the desktop panel.")
        reader = threading.Thread(target=self.read, daemon=True)
        reader.start()
        self.label(f"OPEN DIVE    /    {model}", 10, "#9eacf9")
        self.label(task, 13)
        self.preview = self.label("", 10)
        self.description = self.label("", 11)
        self.buttons = tk.Frame(self.root, bg=BG)
        self.buttons.pack(fill="x", pady=8)
        self.button("Stop   Esc", self.stop, "#383b47")
        self.allow = self.button("Start in 4 seconds", self.begin, "#5655cf")
        self.description.configure(text="Your X11 desktop will be captured locally after you switch to your target app. Review each step. Press Esc anywhere to stop.")
        self.root.after(60, self.poll)
        self.root.mainloop()
        self.cancel.set()
        reader.join(timeout=.3)
        self.listener.stop()
        self.display.close()

    def label(self, text, size, color="white"):
        label = tk.Label(self.root, text=text, font=("Sans",size), fg=color, bg=BG,
                         wraplength=500, justify="left")
        label.pack(anchor="w", pady=4)
        return label

    def button(self, text, command, color):
        b = tk.Button(self.buttons, text=text, command=command, bg=color, fg="white",
                      relief="flat", padx=14, pady=8)
        b.pack(side="right", padx=5)
        return b

    def failed(self, kind, value, _):
        send(event=f"Desktop stopped. {value}")
        self.stop()

    def key_press(self, key):
        if key == keyboard.Key.esc:
            self.cancel.set()

    def read(self):
        while not self.cancel.is_set():
            if not select.select([sys.stdin], [], [], .1)[0]:
                continue
            line = sys.stdin.readline()
            if not line:
                break
            reply = json.loads(line)
            if reply.get("stop"):
                break
            self.queue.put(reply["proposal"])
        self.cancel.set()

    def stop(self):
        self.cancel.set()
        self.root.destroy()

    def poll(self):
        if self.cancel.is_set() or not self.listener.is_alive():
            self.stop()
            return
        if not self.queue.empty():
            self.review(validate(self.queue.get()))
        self.root.after(60, self.poll)

    def begin(self):
        self.root.withdraw()
        send(event="Switch to the target app. Capturing in 4 seconds.")
        self.root.after(4000, self.capture)

    def focus(self):
        win = self.display.get_input_focus().focus
        return getattr(win, "id", win)

    def capture(self):
        if self.cancel.is_set():
            return
        self.active = self.focus()
        self.original = ImageGrab.grab(xdisplay="").convert("RGB")
        image = self.original.copy()
        image.thumbnail((1400, 900), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        image.save(buf, "PNG")
        send(image=base64.b64encode(buf.getvalue()).decode(), history=self.history)

    def review(self, action):
        self.action = action
        image = self.original.copy()
        image.thumbnail((520, 305))
        kind = action["action"]
        if kind == "click":
            x, y = pixel(action, image.size)
            ImageDraw.Draw(image).ellipse((x-9, y-9, x+9, y+9), outline="#ff315c", width=3)
            description = f"Click at {pixel(action, self.original.size)}"
        elif kind == "done":
            description = action["text"]
        else:
            description = kind.capitalize() + " " + repr(list(action.values())[1])
        self.summary = description
        self.photo = ImageTk.PhotoImage(image)
        self.preview.configure(image=self.photo)
        self.description.configure(text=description)
        if kind == "done":
            self.allow.configure(text="Finish", command=self.stop)
            send(event=description)
        else:
            self.allow.configure(text="Approve one action", command=self.approve)
            send(event="Review the proposed action in the native panel.")
        self.root.deiconify()
        self.root.lift()

    def approve(self):
        self.allow.configure(state="disabled")
        self.root.withdraw()
        self.root.after(500, self.apply)

    def apply(self):
        fresh = ImageGrab.grab(xdisplay="").convert("RGB")
        if self.active != self.focus() or not unchanged(self.original, fresh, self.action):
            send(event="The target changed. Stopped before sending input.")
            self.stop()
            return
        if self.cancel.is_set():
            return
        perform(self.action, fresh.size, self.cancel)
        if self.cancel.is_set():
            return
        send(event=self.summary)
        self.history.append(self.action)
        self.allow.configure(state="normal")
        if len(self.history) >= 10:
            send(event="Reached 10 steps. Start another session to continue.")
            self.stop()
        else:
            self.root.after(700, self.capture)


if __name__ == "__main__":
    Panel(**json.loads(sys.stdin.readline()))
