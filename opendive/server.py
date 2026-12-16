"""Serve the local UI. Static files are allowlisted, all operations require a same-origin token."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import mimetypes
import os
from pathlib import Path
import secrets
import threading
from urllib.parse import urlsplit
import sys

from . import assistance, benchmark, capabilities, desktop, models, routines, sandbox, writer_job

WEB = Path(__file__).parent / "web"
REPORT = models.ROOT / "benchmarks" / "local.json"
TOKEN = secrets.token_urlsafe(32)
registry = {}


def native_available():
    modules = ["pynput", "PIL", "tkinter"]
    if sys.platform.startswith("linux"):
        if not os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"):
            return False
        modules.append("Xlib")
    elif sys.platform == "darwin":
        modules.extend(["Quartz", "AppKit", "HIServices", "ScreenCaptureKit"])
    elif sys.platform != "win32":
        return False
    return all(importlib.util.find_spec(name) for name in modules)


def config():
    from . import setup
    global registry
    catalog = models.available()
    registry = {entry["id"]: entry for entry in catalog}
    native = native_available()
    speech = setup.speech_available()
    writer = REPORT.with_name("osworld-writer.json")
    cap = REPORT.with_name("capabilities.json")
    return dict(macOS=sys.platform == "darwin", packaged=bool(getattr(sys, "frozen", False)),
                capabilities=json.loads(cap.read_text(encoding="utf-8")) if cap.is_file() else None,
                groups=capabilities.GROUPS, textGroups=capabilities.TEXT, routines=routines.STARTERS,
                writer=json.loads(writer.read_text(encoding="utf-8")) if writer.is_file() else None,
                writerAvailable=writer_job.available(), models=catalog,
                suites={**benchmark.SUITES, "writer": 4, **benchmark.EXTENDED},
                extended=benchmark.extended_catalog(), native=native, state=sandbox.empty(),
                speech=speech, checks=setup.diagnose(catalog,native,speech),
                reference=json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.is_file() else None)


def dispatch(path, data, *, progress=None):
    if path == "/api/config":
        return config()
    if path in ("/api/mac", "/api/mac/model") and sys.platform == "darwin":
        from . import macos, downloads
        if path == "/api/mac/model":
            return downloads.dispatch(data)
        if not native_available():
            raise ValueError("Install the macOS desktop dependencies and restart Open Dive.")
        if "permission" in data:
            macos.request(data["permission"])
            return {}
        try:
            ollama = isinstance(models.ollama("tags", timeout=1).get("models"), list)
        except (OSError, ValueError):
            ollama = False
        return dict(permissions=macos.permissions(), ollama=ollama, download=downloads.dispatch({}))
    if path == "/api/preview":
        return benchmark.preview(data["suite"], data["index"], data["history"], seed=data.get("seed",0))
    if path == "/api/endurance":
        path = REPORT.with_name("endurance.json")
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    if path == "/api/voice":
        return dict(text=models.transcribe(data))
    if path == "/api/step":
        return sandbox.step(data["state"], data["action"])
    if path == "/api/routine/inspect":
        return routines.inspect(data["routine"])
    if path == "/api/routine/preview":
        return routines.preview(data["routine"], data["values"], data["state"])
    if path == "/api/status":
        return desktop.status()
    if path == "/api/stop":
        return desktop.status(stop=True)
    if path == "/api/control":
        desktop.steer(data["command"], data.get("task"))
        return {}
    model = data.get("model")
    if model not in registry:
        raise ValueError("Select an available model in Models.")
    if path == "/api/check-model":
        from . import setup
        return setup.preview(model)
    if path == "/api/routine/judge":
        return routines.judge(model, data["routine"], data["values"])
    if path == "/api/plan":
        state = sandbox.check_state(data["state"])
        options = assistance.for_app(assistance.settings(data.get("options")), "sandbox:" + state["app"])
        actions, ms = sandbox.plan(model, data["task"], state, options)
        return dict(frames=sandbox.simulate(data["state"], actions), ms=ms)
    if path == "/api/desktop":
        if not registry[model]["vision"]:
            raise ValueError("Choose a vision model first.")
        if not native_available():
            raise ValueError("Desktop capture unavailable. Check display and dependencies.")
        if sys.platform == "darwin":
            from . import macos
            macos.check(data.get("mode", "review"))
        desktop.start(model, sandbox.clean(data["task"], 800), data.get("mode", "review"),data.get("options"))
        return {}
    if path == "/api/writer":
        if not registry[model]["vision"]:
            raise ValueError("Writer requires an installed vision model.")
        return writer_job.evaluate(model)
    if path == "/api/evaluate":
        if data["suite"]=="capabilities":
            index=data["index"]
            if type(index) is not int or (index>=capabilities.TEXT*4 and not registry[model]["vision"]):
                raise ValueError("This group requires a vision model.")
            return capabilities.evaluate(model,index)
        if data["suite"] in benchmark.VISUAL and not registry[model]["vision"]:
            raise ValueError("Only vision models can run this suite.")
        return benchmark.evaluate(model, data["suite"], data["index"], seed=data.get("seed",0), progress=progress)
    raise ValueError("Unknown operation.")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, status, data, content_type="application/json"):
        raw = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; style-src 'self' 'unsafe-inline'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def valid_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def stream_case(self, data):
        """Flush progress between calls. A closed browser stops this case."""
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Connection", "close")
        self.end_headers()
        def send(event):
            self.wfile.write((json.dumps(event)+"\n").encode())
            self.wfile.flush()
        try:
            result=dispatch("/api/evaluate", data, progress=send)
            send({"result":result})
        except (BrokenPipeError,ConnectionResetError):
            return
        except Exception as exc:
            send({"error":str(exc)[:260] or "Could not run this case."})

    def do_GET(self):
        if not self.valid_host():
            return self.respond(403, {})
        name = urlsplit(self.path).path[1:] or "index.html"
        if "/" in name or not name.endswith((".css", ".js", ".html", ".svg")) or not (WEB / name).is_file():
            return self.respond(404, {})
        data = (WEB / name).read_bytes()
        if name == "index.html":
            data = data.replace(b"__TOKEN__", TOKEN.encode())
        content_type = "text/javascript" if name.endswith(".js") else mimetypes.guess_type(name)[0]
        self.respond(200, data, content_type)

    def do_POST(self):
        if (not self.valid_host() or self.headers.get("Origin") != "http://" + self.headers["Host"]
                or self.headers.get("X-Open-Dive") != TOKEN):
            return self.respond(403, {"error":"Reload Open Dive to reconnect."})
        try:
            length = int(self.headers["Content-Length"])
            if length < 0 or length > (960000 if self.path == "/api/voice" else 65536):
                raise ValueError("Request too large.")
            data = self.rfile.read(length)
            if self.path != "/api/voice":
                data = json.loads(data)
                if not isinstance(data, dict):
                    raise ValueError("Invalid request.")
            if (self.path=="/api/evaluate" and data.get("suite") in benchmark.EXTENDED
                    and self.headers.get("Accept")=="application/x-ndjson"):
                return self.stream_case(data)
            result = dispatch(self.path, data)
        except (KeyError, TypeError, ValueError) as exc:
            return self.respond(400, {"error":str(exc)[:250] or "Invalid request."})
        except Exception as exc:
            return self.respond(500, {"error":"Could not run locally. " + str(exc)[:260]})
        self.respond(200, result)


def serve(port):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=models.release_idle, daemon=True).start()
    print(f"Open Dive   http://127.0.0.1:{server.server_port}   ·   Ctrl+C to stop", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        desktop.status(stop=True)
        server.server_close()
