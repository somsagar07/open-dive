"""macOS desktop services. System dialogs only follow an explicit setup action."""
import os
import subprocess
import sys
import threading

PANES = {
    "screen": ("Screen & System Audio Recording", "Privacy_ScreenCapture"),
    "input": ("Input Monitoring", "Privacy_ListenEvent"),
    "accessibility": ("Accessibility", "Privacy_Accessibility"),
}


def permissions():
    import HIServices
    import Quartz

    return {
        "screen": bool(Quartz.CGPreflightScreenCaptureAccess()),
        "input": bool(Quartz.CGPreflightListenEventAccess()),
        "accessibility": bool(HIServices.AXIsProcessTrusted()),
    }


def check(mode):
    grants = permissions()
    missing = [title for name, (title, _) in PANES.items()
               if not grants[name] and (name != "accessibility" or mode not in ("guide", "ask"))]
    if missing:
        raise ValueError("Open Settings → Mac setup and enable " + ", ".join(missing) + ". Then relaunch.")


def request(name):
    if name not in PANES:
        raise ValueError("Unknown permission.")

    def show():
        import HIServices
        import Quartz

        if name == "screen":
            Quartz.CGRequestScreenCaptureAccess()
        elif name == "input":
            Quartz.CGRequestListenEventAccess()
        else:
            HIServices.AXIsProcessTrustedWithOptions({HIServices.kAXTrustedCheckOptionPrompt: True})
        subprocess.Popen(["/usr/bin/open", "x-apple.systempreferences:com.apple.preference.security?" + PANES[name][1]])

    if getattr(sys, "frozen", False):
        from PyObjCTools import AppHelper
        AppHelper.callAfter(show)
    else:
        show()


def _wait(start):
    """Wait for a ScreenCaptureKit callback without holding the Python interpreter."""
    finished = threading.Event()
    result = []

    def on_result(value, error):
        result.append((value, error))
        finished.set()

    start(on_result)
    if not finished.wait(5):
        raise RuntimeError("Screen capture timed out. Check Screen Recording in System Settings.")
    value, error = result[0]
    if error is not None or value is None:
        raise RuntimeError("Screen capture failed. Check Screen Recording and reopen Open Dive.")
    return value


def pixels(image, size):
    """Render a Core Graphics image in display points, including on Retina screens."""
    import Quartz as q
    from PIL import Image

    width, height = size
    data = bytearray(width * height * 4)
    ctx = q.CGBitmapContextCreate(data, width, height, 8, width * 4, q.CGColorSpaceCreateDeviceRGB(),
                                  q.kCGImageAlphaNoneSkipLast | q.kCGBitmapByteOrder32Big)
    if ctx is None:
        raise RuntimeError("Could not create the screen image.")
    q.CGContextDrawImage(ctx, q.CGRectMake(0, 0, width, height), image)
    return Image.frombytes("RGB", size, bytes(data), "raw", "RGBX")


class Display:
    """Keep ScreenCaptureKit frames in memory and bind actions to the primary display."""
    def __init__(self):
        import Quartz as q
        self.display_id = q.CGMainDisplayID()
        bounds = q.CGDisplayBounds(self.display_id)
        self.size = (int(bounds.size.width), int(bounds.size.height))
        self.filter = None
        self.owner = None

    def grab(self):
        import Quartz as q
        import ScreenCaptureKit as sc
        if self.display_id != q.CGMainDisplayID() or self.size != tuple(q.CGDisplayBounds(self.display_id).size):
            raise RuntimeError("The primary display changed. Start a new session.")
        if self.filter is None:
            content = _wait(lambda cb: sc.SCShareableContent
                            .getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_(
                                True, True, cb))
            display = next((item for item in content.displays() if item.displayID() == self.display_id), None)
            if not display:
                raise RuntimeError("Primary display unavailable.")
            self.filter = sc.SCContentFilter.alloc().initWithDisplay_excludingWindows_(display, [])
            self.config = sc.SCStreamConfiguration.alloc().init()
            self.config.setWidth_(self.size[0])
            self.config.setHeight_(self.size[1])
            self.config.setShowsCursor_(False)
        image = _wait(lambda cb: sc.SCScreenshotManager.captureImageWithFilter_configuration_completionHandler_(
            self.filter, self.config, cb))
        return pixels(image, self.size)

    def window(self):
        import Quartz as q
        from AppKit import NSWorkspace
        front = NSWorkspace.sharedWorkspace().frontmostApplication()
        if not front or front.processIdentifier() == os.getpid():
            return None
        pid = front.processIdentifier()
        items = q.CGWindowListCopyWindowInfo(q.kCGWindowListOptionOnScreenOnly, q.kCGNullWindowID)
        for item in items or ():
            if item.get("kCGWindowOwnerPID") != pid or item.get("kCGWindowLayer") != 0:
                continue
            b = item["kCGWindowBounds"]
            x, y, w, h = (b[k] for k in ("X", "Y", "Width", "Height"))
            if x < 0 or y < 0 or x + w > self.size[0] or y + h > self.size[1]:
                return None
            self.owner = front
            return item["kCGWindowNumber"], (x, y, x + w, y + h)
        return None

    def restore(self):
        """Return focus only if the user just clicked our own review panel."""
        from AppKit import NSApplication, NSWorkspace
        front = NSWorkspace.sharedWorkspace().frontmostApplication()
        if self.owner and front and front.processIdentifier() == os.getpid():
            NSApplication.sharedApplication().yieldActivationToApplication_(self.owner)
            self.owner.activateWithOptions_(0)
