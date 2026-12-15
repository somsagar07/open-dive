"""Build one architecture at a time on macOS using PyInstaller."""
from pathlib import Path

root = Path(SPECPATH).parent
resources = root / "build" / "mac-resources"
analysis = Analysis(
    [str(root / "macos" / "entry.py")],
    pathex=[str(root)],
    binaries=[(str(resources / "whisper-cli"), "voice")],
    datas=[
        (str(root / "opendive" / "web"), "opendive/web"),
        (str(root / "benchmarks" / "local.json"), "benchmarks"),
        (str(root / "benchmarks" / "capabilities.json"), "benchmarks"),
        (str(root / "benchmarks" / "endurance.json"), "benchmarks"),
        (str(root / "benchmarks" / "osworld-writer.json"), "benchmarks"),
        (str(resources / "tiny.en.bin"), "voice"),
        (str(resources / "Licenses"), "Licenses"),
    ],
    hiddenimports=[
        "pynput._util.darwin", "pynput.keyboard._darwin", "pynput.mouse._darwin",
        "Quartz", "AppKit", "HIServices", "ScreenCaptureKit", "WebKit", "PyObjCTools.AppHelper",
    ],
    excludes=["torch", "torchvision", "transformers", "numpy", "Xlib", "pynput._util.xorg"],
)
pyz = PYZ(analysis.pure)
exe = EXE(pyz, analysis.scripts, [], exclude_binaries=True, name="Open Dive", console=False, upx=False)
coll = COLLECT(exe, analysis.binaries, analysis.datas, upx=False, name="Open Dive")
app = BUNDLE(
    coll,
    name="Open Dive.app",
    icon=str(resources / "OpenDive.icns"),
    bundle_identifier="com.github.somsagar07.opendive",
    info_plist={
        "CFBundleDisplayName": "Open Dive",
        "CFBundleShortVersionString": "0.5.0",
        "CFBundleVersion": "6",
        "NSMicrophoneUsageDescription": "Transcribe your voice locally when you start listening in the command panel.",
        "LSMinimumSystemVersion": "14.0",
        "LSUIElement": True,
        "NSHighResolutionCapable": True,
        "NSScreenCaptureUsageDescription": "Open Dive sees the primary screen during a desktop task.",
        "NSInputMonitoringUsageDescription": "Press Esc to stop or F8 to pause a desktop task.",
        "NSAccessibilityUsageDescription": "Send approved clicks and keystrokes to the selected app.",
    },
)
