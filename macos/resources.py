"""Build the app icon from the project's vector mark and collect dependency notices."""
from importlib import metadata
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig

from AppKit import (
    NSApplication, NSBezierPath, NSBitmapImageFileTypePNG, NSBitmapImageRep,
    NSColor, NSCompositingOperationSourceOver, NSImage, NSMakeRect,
)

root = Path(__file__).resolve().parents[1]
resources = root / "build" / "mac-resources"


def icon():
    NSApplication.sharedApplication()
    mark = NSImage.alloc().initWithContentsOfFile_(str(root / "opendive" / "web" / "mark.svg"))
    if not mark:
        raise RuntimeError("Cannot decode the app mark.")
    icons = resources / "OpenDive.iconset"
    icons.mkdir(exist_ok=True)
    for size in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            n = size * scale
            output = NSImage.alloc().initWithSize_((n, n))
            output.lockFocus()
            NSColor.whiteColor().setFill()
            rect = NSMakeRect(n*.07, n*.07, n*.86, n*.86)
            NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, n*.19, n*.19).fill()
            mark.drawInRect_fromRect_operation_fraction_(
                NSMakeRect(n*.16, n*.16, n*.68, n*.68), NSMakeRect(0, 0, 0, 0),
                NSCompositingOperationSourceOver, 1.0)
            output.unlockFocus()
            rep = NSBitmapImageRep.imageRepWithData_(output.TIFFRepresentation())
            png = rep.representationUsingType_properties_(NSBitmapImageFileTypePNG, {})
            filename = f"icon_{size}x{size}" + ("@2x" if scale == 2 else "") + ".png"
            path = icons / filename
            path.write_bytes(bytes(png))
            # Drawing on a Retina host may give us double-resolution output.
            if rep.pixelsWide() != n:
                subprocess.run(["sips", "-z", str(n), str(n), str(path)], check=True)
    subprocess.run(["iconutil", "-c", "icns", str(icons)], check=True)


def notices():
    folder = resources / "Licenses"
    folder.mkdir(exist_ok=True)
    shutil.copyfile(root / "LICENSE", folder / "Open Dive.txt")
    python_license = Path(sysconfig.get_path("stdlib")) / "LICENSE.txt"
    if python_license.exists():
        shutil.copyfile(python_license, folder / "Python.txt")
    for package in metadata.distributions():
        name = package.metadata["Name"]
        if not name.lower().startswith(("pillow", "pynput", "six", "pyobjc", "pyinstaller")):
            continue
        for file in package.files or []:
            if file.name.lower().startswith(("copying", "license", "notice")):
                label = file.name.removesuffix(".txt")
                shutil.copyfile(file.locate(), folder / f"{name}-{label}.txt")
    for file in Path(sys.base_prefix).glob("lib/t[ck]*.*/license.terms"):
        shutil.copyfile(file, folder / f"{file.parent.name}.txt")


if __name__ == "__main__":
    icon()
    notices()
