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
