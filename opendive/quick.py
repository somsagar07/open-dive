"""The packaged Mac app's movable command panel. Shortcut monitoring is opt-in."""

import time

SHORTCUTS = (
    ("Off", None),
    ("Control + Option + Space", 49),
    ("Control + Option + D", 2),
    ("Control + Option + J", 38),
)


def matches(choice, keycode, modifiers, expected, repeat=False):
    return (
        not repeat
        and 0 < choice < len(SHORTCUTS)
        and keycode == SHORTCUTS[choice][1]
        and modifiers == expected
    )


class CommandPanel:
    def __init__(self, url, delegate):
        import AppKit as kit
        from Foundation import NSURL, NSURLRequest
        from WebKit import WKWebView, WKWebViewConfiguration

        self.kit = kit
        self.monitors = []
        self.choice = 0
        frame = kit.NSScreen.mainScreen().visibleFrame()
        w, h = min(440, frame.size.width), min(560, frame.size.height - 30)
        origin = (
            frame.origin.x + (frame.size.width - w) / 2,
            frame.origin.y + frame.size.height - h - 28,
        )
        style = (
            kit.NSWindowStyleMaskTitled
            | kit.NSWindowStyleMaskClosable
            | kit.NSWindowStyleMaskResizable
        )
        panel = self.panel = (
            kit.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
                (origin, (w, h)), style, kit.NSBackingStoreBuffered, False
            )
        )
        panel.setReleasedWhenClosed_(False)
        panel.setHidesOnDeactivate_(False)
        panel.setLevel_(kit.NSFloatingWindowLevel)
        panel.setTitle_("Open Dive · Quick panel")
        panel.setContentMinSize_((360, 420))
        panel.setDelegate_(delegate)
        config = WKWebViewConfiguration.alloc().init()
        self.view = WKWebView.alloc().initWithFrame_configuration_(
            ((0, 0), (w, h)), config
        )
        panel.setContentView_(self.view)
        request = NSURLRequest.requestWithURL_(NSURL.URLWithString_(url + "/#quick"))
        self.view.loadRequest_(request)

    def signal(self, name):
        self.view.evaluateJavaScript_completionHandler_(
            "window.dispatchEvent(new Event('open-dive-" + name + "'))", None
        )

    def hide(self):
        self.signal("hide")
        self.panel.orderOut_(None)

    def toggle(self):
        if self.panel.isVisible():
            self.hide()
        else:
            self.kit.NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
            self.panel.makeKeyAndOrderFront_(None)
            self.signal("focus")

    def hotkey(self, event):
        kit = self.kit
        flags = (
            event.modifierFlags() & kit.NSEventModifierFlagDeviceIndependentFlagsMask
        )
        return matches(
            self.choice,
            event.keyCode(),
            flags,
            kit.NSEventModifierFlagControl | kit.NSEventModifierFlagOption,
            event.isARepeat(),
        )

    def monitor(self, choice):
        kit = self.kit
        for item in self.monitors:
            kit.NSEvent.removeMonitor_(item)
        self.monitors.clear()
        self.choice = choice
        if not choice:
            return

        def local(event):
            if self.hotkey(event):
                self.toggle()
                return None
            return event

        def other(event):
            if self.hotkey(event):
                self.toggle()

        # Only match a key code and modifiers. Never request typed characters.
        for handler, install in (
            (local, kit.NSEvent.addLocalMonitorForEventsMatchingMask_handler_),
            (other, kit.NSEvent.addGlobalMonitorForEventsMatchingMask_handler_),
        ):
            item = install(kit.NSEventMaskKeyDown, handler)
            if item is not None:
                self.monitors.append(item)

    def verify(self):
        """Load the real WebKit UI in a hidden panel without using system input."""
        from Foundation import NSDate, NSRunLoop

        deadline = time.monotonic() + 20
        result = []
        while not result and time.monotonic() < deadline:
            if not self.view.isLoading():
                self.view.evaluateJavaScript_completionHandler_(
                    "document.body?.classList.contains('quick') && !!document.querySelector('#prompt')",
                    lambda value, error: (
                        result.append(True) if value and not error else None
                    ),
                )
            NSRunLoop.currentRunLoop().runUntilDate_(
                NSDate.dateWithTimeIntervalSinceNow_(0.15)
            )
        if not result:
            raise RuntimeError("The compact WebKit workspace did not load.")
        print("PASS Mac floating panel and compact workspace", flush=True)
