"""Primary display capture, foreground window bounds and constrained input."""

import sys

from PIL import ImageGrab

from . import assistance, control, vision


def prepare(mode="review"):
    if sys.platform == "win32":
        import ctypes

        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(-4)
        except AttributeError:
            ctypes.windll.user32.SetProcessDPIAware()
    elif sys.platform == "darwin":
        from . import macos

        macos.check(mode)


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
            self.user.SetForegroundWindow.argtypes = (wintypes.HWND,)
            self.user.GetWindowRect.argtypes = (
                wintypes.HWND,
                ctypes.POINTER(wintypes.RECT),
            )
            self.size = (self.user.GetSystemMetrics(0), self.user.GetSystemMetrics(1))
        elif sys.platform == "darwin":
            from .macos import Display

            self.mac = Display()
            self.size = self.mac.size
        else:
            raise RuntimeError("Unsupported display.")

    def close(self):
        if hasattr(self, "display"):
            self.display.close()

    def grab(self):
        if hasattr(self, "mac"):
            return self.mac.grab()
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
        elif hasattr(self, "mac"):
            return self.mac.window()
        return None

    def app_key(self, window):
        """Best-effort app identity for preferences. Never collect a document title."""
        try:
            if hasattr(self, "mac"):
                name = self.mac.owner.bundleIdentifier()
                return "mac:" + name if name else None
            if hasattr(self, "display"):
                # A reparenting window manager can put WM_CLASS below the frame.
                win = self.display.get_input_focus().focus
                root = self.display.screen().root
                name = None
                for _ in range(32):
                    if not hasattr(win, "id") or win.id == root.id:
                        break
                    identity = win.get_wm_class()
                    if identity and identity[1]:
                        name = identity[1]
                    if win.id == window[0]:
                        return "x11:" + name if name else None
                    win = win.query_tree().parent
                return None
            if sys.platform == "win32":
                return _windows_app_key(window[0])
        except Exception:
            # The window may close or deny access during identity lookup.
            return None

    def restore(self):
        if hasattr(self, "mac"):
            self.mac.restore()

    def remember(self, window):
        """Store a local owner handle, never expose native identifiers to the model."""
        if hasattr(self, "mac"):
            return self.mac.owner
        if hasattr(self, "display"):
            return self.display.create_resource_object("window", window[0])
        return window[0]

    def activate(self, handle):
        if hasattr(self, "mac"):
            handle.activateWithOptions_(0)
        elif hasattr(self, "display"):
            from Xlib import X

            handle.configure(stack_mode=X.Above)
            handle.set_input_focus(X.RevertToParent, X.CurrentTime)
            self.display.sync()
        else:
            self.user.SetForegroundWindow(handle)


def _windows_app_key(hwnd):
    import ctypes
    import ntpath
    from ctypes import wintypes as w

    kernel = ctypes.windll.kernel32
    get_pid = ctypes.windll.user32.GetWindowThreadProcessId
    get_pid.argtypes = (w.HWND, ctypes.POINTER(w.DWORD))
    pid = w.DWORD()
    if not get_pid(hwnd, ctypes.byref(pid)):
        return None
    kernel.OpenProcess.argtypes = (w.DWORD, w.BOOL, w.DWORD)
    kernel.OpenProcess.restype = w.HANDLE
    kernel.CloseHandle.argtypes = (w.HANDLE,)
    query = kernel.QueryFullProcessImageNameW
    query.argtypes = (w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD))
    handle = kernel.OpenProcess(
        0x1000, False, pid.value
    )  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return None
    try:
        size = w.DWORD(32768)
        buf = ctypes.create_unicode_buffer(size.value)
        if query(handle, 0, buf, ctypes.byref(size)):
            return "win:" + ntpath.basename(buf.value).casefold()
    finally:
        kernel.CloseHandle(handle)


def within(window, action, size, pointer=None):
    if not window:
        return False
    if action["action"] == "drag":
        return all(
            within(
                window,
                dict(action="click", x=action[prefix + "x"], y=action[prefix + "y"]),
                size,
            )
            for prefix in ("", "end_")
        )
    if action["action"] == "click":
        x, y = vision.pixel(action, size)
    elif action["action"] == "scroll":
        x, y = pointer
    else:
        return True
    left, top, right, bottom = window[1]
    return left <= x < right and top <= y < bottom


def perform(action, size, stop, focused=lambda: True, pace="balanced"):
    from pynput import keyboard, mouse

    action = control.validate(action)
    _, movement, interval, _ = assistance.PACE[pace]
    keys = keyboard.Controller()
    if stop.is_set() or not focused():
        return
    if action["action"] in ("click", "drag"):
        pointer = mouse.Controller()

        def move(to):
            x, y = pointer.position
            steps = max(3, movement // 15)
            for i in range(1, steps + 1):
                if stop.wait(movement / steps / 1000) or not focused():
                    return False
                pointer.position = (
                    round(x + (to[0] - x) * i / steps),
                    round(y + (to[1] - y) * i / steps),
                )
            return not stop.is_set() and focused()

        if not move(vision.pixel(action, size)):
            return
        if action["action"] == "click":
            pointer.click(mouse.Button.left)
        else:
            end = vision.pixel(dict(x=action["end_x"], y=action["end_y"]), size)
            pointer.press(mouse.Button.left)
            try:
                move(end)
            finally:
                pointer.release(mouse.Button.left)
    elif action["action"] == "type":
        for ch in action["text"]:
            if stop.wait(interval / 1000) or not focused():
                return
            keys.type(ch)
    elif action["action"] == "key":
        name = action["key"]
        if name in control.SHORTCUTS:
            key = control.SHORTCUTS[name]
            modifier = (
                keyboard.Key.cmd if sys.platform == "darwin" else keyboard.Key.ctrl
            )
            with keys.pressed(modifier):
                keys.tap(getattr(keyboard.Key, key) if len(key) > 1 else key)
        else:
            keys.tap(getattr(keyboard.Key, name))
    elif action["action"] == "scroll":
        mouse.Controller().scroll(0, 3 if action["direction"] == "up" else -3)
