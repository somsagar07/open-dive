"""Primary display capture, foreground window bounds and constrained input."""
import sys

from PIL import ImageGrab

from . import control, vision


def prepare():
    if sys.platform == "win32":
        import ctypes
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
        except AttributeError:
            ctypes.windll.user32.SetProcessDPIAware()
    elif sys.platform == "darwin":
        import Quartz
        if not Quartz.CGPreflightScreenCaptureAccess() or not Quartz.AXIsProcessTrusted():
            raise RuntimeError("Allow Screen Recording and Accessibility in macOS System Settings.")


class Screen:
    def __init__(self, root=None):
        if sys.platform.startswith("linux"):
            from Xlib import display
            self.display = display.Display()
        elif sys.platform == "win32":
            import ctypes
            from ctypes import wintypes
            self.user = ctypes.windll.user32
            self.user.GetForegroundWindow.restype = wintypes.HWND
            self.user.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
            self.size = (self.user.GetSystemMetrics(0), self.user.GetSystemMetrics(1))
        elif sys.platform == "darwin":
            self.size = (root.winfo_screenwidth(), root.winfo_screenheight())
        else:
            raise RuntimeError("Unsupported display.")

    def close(self):
        if hasattr(self, "display"):
            self.display.close()

    def grab(self):
        if hasattr(self, "display"):
            return ImageGrab.grab(xdisplay="").convert("RGB")
        image = ImageGrab.grab(bbox=(0, 0, *self.size)).convert("RGB")
        if image.size != self.size:
            image = image.resize(self.size)
        return image

    def window(self):
        """Return a stable native window ID and its rectangle in input coordinates."""
        if hasattr(self, "display"):
            win = self.display.get_input_focus().focus
            root = self.display.screen().root
            if not hasattr(win, "id") or win.id == root.id:
                return None
            while True:
                parent = win.query_tree().parent
                if parent.id == root.id:
                    break
                win = parent
            geom = win.get_geometry()
            return win.id, (geom.x, geom.y, geom.x + geom.width, geom.y + geom.height)
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes
            hwnd = self.user.GetForegroundWindow()
            r = wintypes.RECT()
            if hwnd and self.user.GetWindowRect(hwnd, ctypes.byref(r)):
                return hwnd, (r.left, r.top, r.right, r.bottom)
        else:
            import Quartz as q
            from AppKit import NSWorkspace
            pid = NSWorkspace.sharedWorkspace().frontmostApplication().processIdentifier()
            for item in q.CGWindowListCopyWindowInfo(q.kCGWindowListOptionOnScreenOnly, q.kCGNullWindowID):
                if item.get("kCGWindowOwnerPID") == pid and item.get("kCGWindowLayer") == 0:
                    b = item["kCGWindowBounds"]
                    x, y = b["X"], b["Y"]
                    return item["kCGWindowNumber"], (x, y, x+b["Width"], y+b["Height"])
        return None


def within(window, action, size, pointer=None):
    if not window:
        return False
    if action["action"] == "click":
        x, y = vision.pixel(action, size)
    elif action["action"] == "scroll":
        x, y = pointer
    else:
        return True
    left, top, right, bottom = window[1]
    return left <= x < right and top <= y < bottom


def perform(action, size, stop, focused=lambda: True):
    from pynput import keyboard, mouse
    action = control.validate(action)
    keys = keyboard.Controller()
    if stop.is_set() or not focused():
        return
    if action["action"] == "click":
        pointer = mouse.Controller()
        pointer.position = vision.pixel(action, size)
        if not stop.wait(.08) and focused():
            pointer.click(mouse.Button.left)
    elif action["action"] == "type":
        for ch in action["text"]:
            if stop.is_set() or not focused():
                return
            keys.type(ch)
    elif action["action"] == "key":
        name = action["key"]
        if name in control.SHORTCUTS:
            key = control.SHORTCUTS[name]
            modifier = keyboard.Key.cmd if sys.platform == "darwin" else keyboard.Key.ctrl
            with keys.pressed(modifier):
                keys.tap(getattr(keyboard.Key, key) if len(key) > 1 else key)
        else:
            keys.tap(getattr(keyboard.Key, name))
    elif action["action"] == "scroll":
        mouse.Controller().scroll(0, 3 if action["direction"] == "up" else -3)
