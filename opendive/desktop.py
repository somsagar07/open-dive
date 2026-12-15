"""The web client may request a session, but only the native dialog can authorize input."""
import base64
import io
import json
import subprocess
import sys
import threading

from . import vision

_guard = threading.Lock()
_current = None


class Session:
    def __init__(self, model, task):
        self.model, self.task = model, task
        self.messages = []
        self.stopped = threading.Event()
        self.finished = False
        self.process = None
        self.pipe = threading.Lock()

    def send(self, message):
        with self.pipe:
            if self.process and self.process.poll() is None:
                try:
                    self.process.stdin.write(json.dumps(message) + "\n")
                    self.process.stdin.flush()
                except BrokenPipeError:
                    pass

    def run(self):
        from PIL import Image
        try:
            self.process = subprocess.Popen([sys.executable, "-m", "opendive.overlay"],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8")
            self.send({"task": self.task, "model": self.model})
            if self.stopped.is_set():
                self.send({"stop": True})
            for line in self.process.stdout:
                msg = json.loads(line)
                if self.stopped.is_set():
                    continue
                if "image" in msg:
                    frame = Image.open(io.BytesIO(base64.b64decode(msg["image"])))
                    self.messages.append("Reading the screen locally…")
                    action, ms = vision.next_action(self.model, frame, self.task, msg["history"])
                    if not self.stopped.is_set():
                        self.send({"proposal": action})
                elif "event" in msg:
                    self.messages.append(msg["event"])
            if self.process.wait():
                self.messages.append("Could not run the native panel. Check the display and desktop dependencies.")
        except Exception as exc:
            self.messages.append("Session ended. " + str(exc)[:250])
        finally:
            self.send({"stop": True})
            self.finished = True


def start(model, task):
    global _current
    with _guard:
        if _current and not _current.finished:
            raise ValueError("A desktop session is already active.")
        _current = Session(model, task)
        threading.Thread(target=_current.run, daemon=True).start()


def status(stop=False):
    with _guard:
        if not _current:
            return dict(done=True, events=[])
        if stop:
            _current.stopped.set()
            _current.send({"stop": True})
        return dict(done=_current.finished or _current.stopped.is_set(), events=_current.messages[:])
