"""Entry point of the signed macOS bundle, including its desktop subprocess."""
import errno
import subprocess
import sys
import threading
import urllib.request

from opendive import desktop, models, server


def panel_probe():
    # Used in build checks. No listeners, permissions, screenshots or input.
    from opendive import overlay
    from PIL import Image
    root = overlay.tk.Tk()
    root.withdraw()
    image = overlay.ImageTk.PhotoImage(Image.new("RGB", (20, 20)))
    root.update()
    assert image.width() == 20 and overlay.keyboard.Key.f8 and overlay.mouse.Button.left
    root.destroy()
    print("PANEL_OK", flush=True)


def self_test(url, wave_path):
    import json
    import re
    import wave
    import HIServices
    import AppKit
    import Quartz as q
    import ScreenCaptureKit as sc
    from opendive import macos

    assert hasattr(HIServices, "AXIsProcessTrustedWithOptions")
    assert hasattr(AppKit.NSApplication, "yieldActivationToApplication_")
    assert hasattr(sc.SCScreenshotManager, "captureImageWithFilter_configuration_completionHandler_")
    assert hasattr(sc.SCShareableContent, "getShareableContentExcludingDesktopWindows_onScreenWindowsOnly_completionHandler_")
    assert hasattr(q, "CGPreflightListenEventAccess")
    # Exercise Core Graphics with a synthetic image, without touching the display.
    ctx = q.CGBitmapContextCreate(None, 4, 4, 8, 16, q.CGColorSpaceCreateDeviceRGB(),
                                  q.kCGImageAlphaNoneSkipLast | q.kCGBitmapByteOrder32Big)
    q.CGContextSetRGBFillColor(ctx, 1, 0, 0, 1)
    q.CGContextFillRect(ctx, q.CGRectMake(0, 0, 4, 4))
    assert macos.pixels(q.CGBitmapContextCreateImage(ctx), (2, 2)).getpixel((0, 0)) == (255, 0, 0)

    result = subprocess.run([sys.executable, "--panel-test"], timeout=45, stdout=subprocess.PIPE, check=True)
    assert b"PANEL_OK" in result.stdout
    http = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(path):
        with http.open(url + path, timeout=20) as response:
            return response.read().decode()

    token = re.search(r'name="token" content="([^"]+)"', get("/"))[1]

    def post(path, body):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        req = urllib.request.Request(url + "/api/" + path, data=raw,
                                     headers={"Origin": url, "X-Open-Dive": token})
        with http.open(req, timeout=60) as response:
            return json.load(response)

    assert "connect()" in get("/app.js") and "macSetup" in get("/mac.js")
    cfg = post("config", {})
    assert get("/setup.js") and cfg["checks"]["sandbox"]["ready"]
    assert post("check-model", {"model": "rules"})["passed"]
    assert cfg["packaged"] and cfg["native"] and cfg["macOS"] and cfg["speech"], list(cfg)
    assert cfg["reference"] and cfg["writer"]
    assert cfg["capabilities"] and cfg["groups"]
    first=cfg["routines"][0]
    assert get("/routines.js") and get("/routines.css")
    trial={"routine":first["routine"],"values":first["examples"][0]}
    preview=post("routine/preview",dict(state=cfg["state"],**trial))
    assert preview["frames"][-1]["state"]["folders"]==["Atlas"]
    assert post("routine/judge",dict(model="rules",**trial))["passed"]
    print("PASS Mac routine preview and model comparison",flush=True)
    assert post("mac/model", {})["state"] == "idle"
    from opendive import benchmark
    endurance = post("endurance", {})
    assert get("/endurance.js") and endurance["suites"] == benchmark.EXTENDED
    assert len(endurance["results"]) == sum(
        count for model in endurance["models"] for suite, count in benchmark.EXTENDED.items()
        if model["vision"] or suite not in benchmark.VISUAL
    ) > 0
    reference = cfg["reference"]
    assert reference["suites"] == benchmark.SUITES
    assert len(reference["results"]) == sum(
        count for model in reference["models"] for suite, count in benchmark.SUITES.items()
        if model["vision"] or suite not in benchmark.VISUAL
    ) > 0
    plan = post("plan", {"model": "rules", "state": cfg["state"], "task": "Create a folder called Atlas"})
    assert plan["frames"][-1]["state"]["folders"] == ["Atlas"]
    with wave.open(wave_path, "rb") as wav:
        assert wav.getframerate() == 16000 and wav.getnchannels() == 1
        words = post("voice", wav.readframes(wav.getnframes()))["text"]
    assert "country" in words.lower(), words
    print("PASS Mac app, desktop helper, Retina buffer, HTTP, reports, sandbox and offline voice", flush=True)


def run(probe=None):
    import AppKit as kit
    from Foundation import NSObject, NSURL, NSUserDefaults
    from opendive import quick

    app = kit.NSApplication.sharedApplication()
    app.setActivationPolicy_(kit.NSApplicationActivationPolicyAccessory)
    try:
        http = server.ThreadingHTTPServer(("127.0.0.1", 0 if probe else 8734), server.Handler)
    except OSError as exc:
        if exc.errno != errno.EADDRINUSE:
            raise
        http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    url = f"http://127.0.0.1:{http.server_port}"

    def show(path=""):
        kit.NSWorkspace.sharedWorkspace().openURL_(NSURL.URLWithString_(url + "/" + path))

    class MenuActions(NSObject):
        def panel_(self, sender):
            command.toggle()

        def shortcut_(self, sender):
            choice=sender.tag()
            command.monitor(choice)
            defaults.setInteger_forKey_(choice,"OpenDiveShortcut")
            for idx,item in enumerate(shortcut_items):
                item.setState_(int(idx==choice))

        def windowWillClose_(self, notification):
            command.signal("hide")

        def workspace_(self, sender):
            show()

        def models_(self, sender):
            show("#models")

        def setup_(self, sender):
            show("#mac-setup")

        def stop_(self, sender):
            desktop.status(stop=True)

        def quit_(self, sender):
            desktop.status(stop=True)
            app.terminate_(None)

        def applicationShouldHandleReopen_hasVisibleWindows_(self, application, visible):
            show()
            return True

    actions = MenuActions.alloc().init()
    app.setDelegate_(actions)
    command = quick.CommandPanel(url,actions)
    defaults = NSUserDefaults.standardUserDefaults()
    item = kit.NSStatusBar.systemStatusBar().statusItemWithLength_(kit.NSVariableStatusItemLength)
    item.button().setTitle_("Open Dive")
    menu = kit.NSMenu.alloc().init()
    for label, action in (("Quick Panel", "panel:"), ("Open Workspace", "workspace:"), ("Models", "models:"), ("Mac Setup…", "setup:"),
                          ("Stop Desktop Session", "stop:"), ("Quit Open Dive", "quit:")):
        entry = menu.addItemWithTitle_action_keyEquivalent_(label, action, "")
        entry.setTarget_(actions)
    shortcut_menu=kit.NSMenu.alloc().init()
    shortcut_items=[]
    shortcut_entry=kit.NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Quick Panel Shortcut", None, "")
    shortcut_entry.setSubmenu_(shortcut_menu)
    menu.insertItem_atIndex_(shortcut_entry,1)
    choice=0 if probe else defaults.integerForKey_("OpenDiveShortcut")
    if not 0<=choice<len(quick.SHORTCUTS):
        choice=0
    for index,(title,_) in enumerate(quick.SHORTCUTS):
        option=shortcut_menu.addItemWithTitle_action_keyEquivalent_(title,"shortcut:","")
        option.setTarget_(actions)
        option.setTag_(index)
        option.setState_(int(index==choice))
        shortcut_items.append(option)
    command.monitor(choice)
    item.setMenu_(menu)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    threading.Thread(target=models.release_idle, daemon=True).start()
    try:
        if probe:
            app.finishLaunching()
            self_test(url, probe)
            command.verify()
        else:
            show()
            app.run()
    finally:
        command.monitor(0)
        desktop.status(stop=True)
        http.shutdown()
        http.server_close()


if __name__ == "__main__":
    if sys.argv[1:] == ["--desktop-panel"]:
        # Keep the output pipe clean even if a driver prints a warning.
        sys.stdout = sys.stderr
        from opendive import overlay
        overlay.main()
    elif sys.argv[1:] == ["--panel-test"]:
        panel_probe()
    elif len(sys.argv) == 3 and sys.argv[1] == "--self-test":
        run(sys.argv[2])
    else:
        run()
