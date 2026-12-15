"""Native session bridge. Keep control messages responsive during inference."""
import base64
import io
import json
import queue
import subprocess
import sys
import threading
import time

from . import sandbox

_guard = threading.Lock()
_current = None
MODES = ("review", "guide", "auto")


class Session:
    def __init__(self, model, task, mode):
        self.model, self.task, self.mode = model, task, mode
        self.messages = []
        self.stopped = threading.Event()
        self.finished = self.paused = False
        self.process = None
        self.pipe = threading.Lock()
        self.frames = queue.Queue(maxsize=1)
        self.ms = 0
        self.last_seen = time.monotonic()

    def send(self, message):
        with self.pipe:
            if self.process and self.process.poll() is None:
                try:
                    self.process.stdin.write(json.dumps(message) + "\n")
                    self.process.stdin.flush()
                except (OSError, ValueError):
                    pass

    def infer(self):
        from PIL import Image
        from . import control
        while not self.stopped.is_set():
            try:
                msg = self.frames.get(timeout=.5)
            except queue.Empty:
                continue
            try:
                frame = Image.open(io.BytesIO(base64.b64decode(msg.pop("image"))))
                result = control.predict(self.model, frame, msg["task"], msg["history"],
                                         msg["feedback"], msg["verify"])
                self.ms += result["ms"]
            except Exception as exc:
                result = {"error": str(exc)[:240]}
            if not self.stopped.is_set():
                self.send(dict(result, epoch=msg["epoch"]))

    def heartbeat(self):
        while not self.stopped.wait(1):
            if time.monotonic() - self.last_seen > 20:
                self.stop()
                return

    def stop(self):
        self.stopped.set()
        self.send({"stop": True})

    def run(self):
        try:
            args = ["--desktop-panel"] if getattr(sys, "frozen", False) else ["-m", "opendive.overlay"]
            self.process = subprocess.Popen([sys.executable, *args],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf8")
            self.send({"task": self.task, "model": self.model, "mode": self.mode})
            if self.stopped.is_set():
                self.stop()
            threading.Thread(target=self.infer, daemon=True).start()
            threading.Thread(target=self.heartbeat, daemon=True).start()
            for line in self.process.stdout:
                msg = json.loads(line)
                if self.stopped.is_set():
                    continue
                if "image" in msg:
                    try:
                        self.frames.get_nowait()
                    except queue.Empty:
                        pass
                    self.frames.put_nowait(msg)
                if "event" in msg:
                    self.messages.append(msg["event"])
                if "paused" in msg:
                    self.paused = msg["paused"]
            if self.process.wait() and not self.stopped.is_set():
                self.messages.append("Could not run the native panel. Check display permissions and dependencies.")
        except Exception as exc:
            self.messages.append("Session ended. " + str(exc)[:250])
        finally:
            self.stop()
            if self.process:
                self.process.stdin.close()
                self.process.stdout.close()
                try:
                    self.process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            self.finished = True


def start(model, task, mode="review"):
    global _current
    if mode not in MODES:
        raise ValueError("Choose Review, Guide or Auto.")
    with _guard:
        if _current and not _current.finished:
            raise ValueError("A desktop session is already active.")
        _current = Session(model, task, mode)
        threading.Thread(target=_current.run, daemon=True).start()


def steer(command, task=None):
    if command not in ("pause", "resume", "redirect"):
        raise ValueError("Unknown desktop control.")
    with _guard:
        if not _current or _current.stopped.is_set() or not _current.process:
            raise ValueError("No active desktop session.")
        msg = {"command": command}
        if command == "redirect":
            msg["task"] = sandbox.clean(task, 800)
        _current.send(msg)


def status(stop=False):
    with _guard:
        if not _current:
            return dict(done=True, events=[])
        if stop:
            _current.stop()
        _current.last_seen = time.monotonic()
        return dict(done=_current.finished or _current.stopped.is_set(), events=_current.messages[:],
                    paused=_current.paused, ms=_current.ms, mode=_current.mode)
