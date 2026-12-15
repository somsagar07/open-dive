"""Run the optional Writer suite outside the web service's display and process."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from . import models


def xvfb():
    local = Path(sys.prefix) / "bin" / "Xvfb"
    return str(local) if os.access(local, os.X_OK) else shutil.which("Xvfb")


def available():
    return bool(sys.platform.startswith("linux") and xvfb() and shutil.which("bwrap")
                and Path("/usr/bin/libreoffice").is_file()
                and all(importlib.util.find_spec(m) for m in
                        ("Xlib", "pynput", "PIL", "docx", "odf", "rapidfuzz", "numpy")))


def evaluate(model):
    if not available():
        raise ValueError("Install the Writer prerequisites listed in the README.")
    # Free GPU memory and serialize runs. Whisper uses a separate CPU lock.
    with models.LOCK, tempfile.TemporaryDirectory() as folder:
        models.unload()
        output = Path(folder) / "result.json"
        command = [sys.executable, "-m", "opendive.osworld", "--model", model,
                   "--xvfb", xvfb(), "--output", str(output)]
        env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY")}
        result = subprocess.run(command, cwd=models.ROOT, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if result.returncode:
            error = result.stderr.strip().splitlines()
            raise ValueError("Writer run failed. " + (error[-1][:180] if error else "Check system dependencies."))
        return json.loads(output.read_text(encoding="utf-8"))
