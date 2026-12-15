"""Drive a native review panel inside the disposable Xvfb display used by verify.py."""
import os

def check_panel():
    if not os.environ.get("OPEN_DIVE_TEST_DISPLAY") == os.environ["DISPLAY"]:
        raise RuntimeError("Use tests.verify --xvfb to start the disposable test display")
    import tkinter as tk
    from unittest.mock import patch
    from opendive import overlay

    frames, events, failures = [], [], []
    def notify(**msg):
        if "event" in msg:
            events.append(msg["event"])
        if "image" in msg:
            frames.append(msg["history"])

    class TestPanel(overlay.Panel):
        def read(self):
            pass

        def failed(self, kind, value, tb):
            failures.append(value)
            self.stop()

        def poll(self):
            if not hasattr(self, "target"):
                self.target = tk.Toplevel(self.root)
                self.target.geometry("800x600+0+0")
                self.field = tk.Entry(self.target)
                self.field.pack(pady=50)
                self.root.withdraw()
                self.field.focus_force()
                self.root.after(250,self.capture)
                self.root.after(12000,self.stop)
            if frames:
                history=frames.pop()
                if not history:
                    self.review({"action":"type","text":"Example"})
                    self.root.after(200,self.confirm)
                else:
                    assert self.field.get()=="Example",self.field.get()
                    self.review({"action":"key","key":"backspace"})
                    self.key_press(overlay.keyboard.Key.esc)
                    assert self.field.get()=="Example"
                    events.append("finished")
            if self.cancel.is_set():
                self.stop()
                return
            self.root.after(60,self.poll)

        def confirm(self):
            assert self.field.get()==""
            self.allow.invoke()
            self.field.focus_force()

    with patch.object(overlay, "send", notify):
        TestPanel(task="Type Example",model="Test fixture")
    if failures:
        raise failures[0]
    assert events[-1]=="finished", events
    print("PASS native review, authorized step, fresh screen and Escape cancellation",flush=True)


def check_modes():
    if not os.environ.get("OPEN_DIVE_TEST_DISPLAY") == os.environ["DISPLAY"]:
        raise RuntimeError("Use tests.verify --xvfb")
    import tkinter as tk
    from unittest.mock import patch
    from opendive import overlay

    class LivePanel(overlay.Panel):
        def read(self):
            pass

        def failed(self, kind, value, tb):
            failures.append(value)
            self.stop()

        def poll(self):
            if not hasattr(self, "field"):
                self.target = tk.Toplevel(self.root)
                self.target.geometry("800x600+0+0")
                self.field = tk.Entry(self.target)
                self.field.pack(pady=50)
                self.root.withdraw()
                self.field.focus_force()
                self.root.after(180, self.capture)
                self.root.after(8000, self.stop)
            if frames:
                message = frames.pop()
                token = message["epoch"]
                if message["verify"]:
                    assert self.field.get() == ("Example" if self.mode == "auto" else "")
                    self.queue.put(dict(epoch=token, status="complete", note="Field checked."))
                elif scenario == "auto" and not self.repairs:
                    self.queue.put(dict(epoch=token, retry="Malformed JSON"))
                else:
                    action = dict(action="type", text="Example")
                    if scenario == "guide":
                        action = dict(action="click", x=500, y=100)
                        self.root.after(250, self.follow)
                    if scenario == "takeover":
                        self.root.after(200, self.move)
                        self.root.after(1100, self.check_takeover)
                    self.queue.put(dict(epoch=token, proposal=action, hint="Test input"))
            super().poll()

        def follow(self):
            assert self.phase == "guiding" and len(self.markers) == 5
            self.approve()
            assert self.phase == "guiding"
            self.key_press(overlay.keyboard.Key.f7)

        def move(self):
            assert self.phase == "pending", self.phase
            overlay.mouse.Controller().move(20, 20)

        def check_takeover(self):
            assert self.phase == "paused", self.phase
            assert not self.markers and self.field.get() == ""
            self.command(dict(command="resume"))
            obsolete = self.epoch
            self.command(dict(command="redirect", task="A different task"))
            self.queue.put(dict(epoch=obsolete, proposal=dict(action="type", text="stale")))
            self.root.after(150, self.check_redirect)

        def check_redirect(self):
            assert self.phase == "ready" and self.task == "A different task"
            assert self.field.get() == ""
            events.append("Takeover checked")
            self.stop()

    for scenario in ("auto", "guide", "takeover"):
        frames, events, failures = [], [], []

        def notify(**msg):
            if "image" in msg:
                frames.append(msg)
            if "event" in msg:
                events.append(msg["event"])

        with patch.object(overlay, "send", notify):
            LivePanel("Try a task", "Test fixture", mode="guide" if scenario=="guide" else "auto")
        if failures:
            raise failures[0]
        assert events[-1] in ("Model check passed. Field checked.", "Takeover checked"), events
    print("PASS auto input, recovery, verification, guide, pointer takeover and stale replies", flush=True)
