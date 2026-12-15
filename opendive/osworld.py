"""Local Linux pilot using four public OSWorld Writer tasks and upstream graders."""
import argparse
from contextlib import contextmanager
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request

from . import control, models, native, writer_job

REV = "824274da89357f35f0be3d2dcb5c1f568c0ebf80"
RAW = f"https://raw.githubusercontent.com/xlang-ai/OSWorld/{REV}/"
HASHES = json.loads(Path(__file__).with_name("writer-sha256.json").read_text())
CACHE = models.ROOT / ".runs" / "osworld"


def fetch(name, url):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    if path.is_file():
        data = path.read_bytes()
    else:
        with urllib.request.urlopen(url, timeout=90) as response:
            data = response.read(32 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != HASHES[name]:
        raise ValueError(f"Unexpected OSWorld file hash for {name}.")
    if not path.is_file():
        path.write_bytes(data)
    return data


def fixtures():
    # Only the pinned, verified upstream metric implementation is loaded.
    # These four DOCX functions never use OCR. No task config is executed.
    source = fetch("docs.py", RAW + "desktop_env/evaluators/metrics/docs.py")
    metrics = {}
    exec(compile(source.replace(b"import easyocr\n", b""), "docs.py", "exec"), metrics)
    for name in HASHES:
        if name.endswith(".json"):
            spec = json.loads(fetch(name, RAW + "evaluation_examples/examples/libreoffice_writer/" + name))
            doc = fetch(spec["id"] + ".docx", spec["config"][0]["parameters"]["files"][0]["url"])
            evaluator = spec["evaluator"]
            args = [evaluator["expected"]["rules"]] if "expected" in evaluator else []
            yield spec, doc, metrics[evaluator["func"]], args


@contextmanager
def running(command, **options):
    process = subprocess.Popen(command, **options)
    try:
        yield process
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


@contextmanager
def isolated_display(binary):
    # All input libraries are imported only after Xvfb allocates a new display.
    with running([binary, "-displayfd", "1", "-nolisten", "tcp", "-screen", "0", "1280x800x24"],
                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as xvfb:
        number = xvfb.stdout.readline().strip().decode()
        if not number.isdecimal() or xvfb.poll() is not None:
            raise RuntimeError("Xvfb could not allocate a display.")
        os.environ.update(DISPLAY=":" + number, XAUTHORITY="/dev/null")
        os.environ.pop("WAYLAND_DISPLAY", None)
        yield number


@contextmanager
def writer(folder, number):
    profile = folder / "profile" / "user"
    profile.mkdir(parents=True)
    (profile / "registrymodifications.xcu").write_text("""<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="ShowTipOfTheDay" oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Save/Document"><prop oor:name="WarnAlienFormat" oor:op="fuse"><value>false</value></prop></item>
</oor:items>""")
    (folder / "passwd").write_text(f"writer:x:{os.getuid()}:{os.getgid()}::/home/writer:/bin/sh\n")
    socket = "/tmp/.X11-unix/X" + number
    command = [
        "bwrap", "--die-with-parent", "--new-session", "--unshare-net", "--unshare-pid",
        "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
        "--symlink", "usr/bin", "/bin", "--ro-bind", "/etc", "/etc", "--dev", "/dev", "--proc", "/proc",
        "--ro-bind", str(folder / "passwd"), "/etc/passwd",
        "--tmpfs", "/tmp", "--ro-bind", socket, socket, "--bind", str(folder), "/home/writer", "--chdir", "/home/writer",
        "--clearenv", "--setenv", "HOME", "/home/writer", "--setenv", "PATH", "/usr/bin:/bin",
        "--setenv", "DISPLAY", ":" + number, "--setenv", "SAL_USE_VCLPLUGIN", "gen",
        "--setenv", "LANG", "C.UTF-8", "/usr/bin/python3", "-c", Path(__file__).with_name("writer_display.py").read_text(),
        "/usr/bin/libreoffice", "--norestore", "--nologo",
        "--nofirststartwizard", "-env:UserInstallation=file:///home/writer/profile", "/home/writer/task.docx",
    ]
    from Xlib import X
    screen = native.Screen()
    try:
        with running(command) as proc:
            for _ in range(200):
                if proc.poll() is not None:
                    raise RuntimeError("Writer exited during startup.")
                for win in screen.display.screen().root.query_tree().children:
                    if win.get_attributes().map_state == X.IsViewable and "libreoffice-writer" in (win.get_wm_class() or ()) and win.get_geometry().width > 800:
                        win.configure(x=0, y=0, width=1280, height=800)
                        win.set_input_focus(X.RevertToParent, X.CurrentTime)
                        screen.display.sync()
                        time.sleep(1)
                        yield screen
                        return
                time.sleep(.1)
            raise RuntimeError("Writer window did not appear.")
    finally:
        screen.close()


def attempt(model, task, screen, limit):
    history, feedback, verify = [], "", False
    checking_step = False
    stats = dict(steps=0, repairs=0, calls=0, inference_ms=0, outcome="step limit")
    target = screen.window()
    if not target:
        raise RuntimeError("Writer did not get focus.")
    while True:
        frame = screen.grab()
        reply = control.predict(model, frame, task, history, feedback, verify)
        stats["inference_ms"] = round(stats["inference_ms"] + reply["ms"], 1)
        stats["calls"] += 1
        print(reply, flush=True)
        fresh = screen.grab()
        if screen.window() != target:
            stats["outcome"] = "focus changed"
            break
        action = reply.get("proposal")
        if not control.unchanged(frame, fresh, action):
            feedback = "Screen changed before input. Reassess."
        elif "retry" in reply:
            feedback = reply["retry"]
        elif verify:
            if checking_step and reply["status"] == "retry":
                verify = checking_step = False
                feedback += " " + reply["note"]
                continue
            if reply["status"] != "retry":
                stats["outcome"] = reply["status"]
                break
            feedback = reply["note"]
        elif action["action"] == "done":
            verify = True
            continue
        elif action["action"] == "blocked":
            stats["outcome"] = "blocked"
            break
        elif len(history) >= limit:
            break
        else:
            from pynput import mouse
            if not native.within(target, action, fresh.size, mouse.Controller().position):
                stats["outcome"] = "outside window"
                break
            native.perform(action, fresh.size, threading.Event(), lambda: screen.window() == target)
            history.append(action)
            stats["steps"] += 1
            time.sleep(.65)
            feedback = control.effect(fresh, screen.grab())
            checking_step = verify = True
            continue
        if stats["repairs"] >= control.MAX_REPAIRS:
            stats["outcome"] = "recovery limit"
            break
        checking_step = verify = False
        stats["repairs"] += 1
    if screen.window() == target:
        from pynput import keyboard
        keys = keyboard.Controller()
        with keys.pressed(keyboard.Key.ctrl):
            keys.tap("s")
        time.sleep(1.2)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--xvfb", default=writer_job.xvfb())
    parser.add_argument("--steps", type=int, default=8, choices=range(1, control.MAX_STEPS+1))
    parser.add_argument("--output", type=Path, default=models.ROOT / ".runs" / "writer.json")
    args = parser.parse_args()
    if not args.xvfb or not shutil.which("bwrap") or not Path("/usr/bin/libreoffice").is_file():
        parser.error("Install Xvfb, bubblewrap and LibreOffice Writer on Linux.")
    if not set(args.model) <= {m["id"] for m in models.available() if m["vision"]}:
        parser.error("Choose installed vision models.")
    report = dict(suite="OSWorld Writer · adapted local subset", revision=REV,
                  created=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  writer=subprocess.check_output(["libreoffice", "--version"], text=True).strip(),
                  display=[1280, 800], step_limit=args.steps, results=[])
    tasks = list(fixtures())
    with isolated_display(args.xvfb) as display:
        for model in args.model:
            for spec, doc, metric, extra in tasks:
                print(model, spec["id"], flush=True)
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "task.docx"
                    path.write_bytes(doc)
                    baseline = metric(str(path), *extra)
                    with writer(path.parent, display) as screen:
                        stats = attempt(model, spec["instruction"], screen, args.steps)
                        score = metric(str(path), *extra)
                    result = dict(model=model, id=spec["id"], metric=spec["evaluator"]["func"],
                                  before=baseline, score=score, **stats)
                    report["results"].append(result)
                    print(result, flush=True)
                    args.output.parent.mkdir(parents=True, exist_ok=True)
                    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n")


if __name__ == "__main__":
    main()
