"""One explicit local Ollama download at a time, shared by the Mac setup views."""
import json
import threading

from . import models

CHOICES = ("qwen3-vl:2b", "qwen3-vl:4b", "qwen3-vl:8b")
_lock = threading.Lock()
_status = {"state": "idle"}
_cancel = threading.Event()


def _pull(model):
    layers = {}
    outcome = {}
    try:
        with models.open_ollama("pull", {"model": model, "stream": True}, timeout=180) as response:
            for line in response:
                if _cancel.is_set():
                    outcome = {"state": "cancelled"}
                    break
                event = json.loads(line)
                if event.get("error"):
                    raise ValueError(str(event["error"])[:160])
                if event.get("status") == "success":
                    outcome = {"state": "complete"}
                    break
                if event.get("digest") and event.get("total"):
                    layers[event["digest"]] = (int(event.get("completed", 0)), int(event["total"]))
                with _lock:
                    _status.update(completed=sum(p[0] for p in layers.values()),
                                   total=sum(p[1] for p in layers.values()))
        if not outcome:
            raise ValueError("The model download ended early. Please retry.")
    except (ValueError, OSError, TypeError, AttributeError) as exc:
        outcome = {"state": "error", "error": str(exc)[:180]}
    finally:
        with _lock:
            _status.update(outcome or {"state": "error", "error": "The download failed."})


def dispatch(data):
    with _lock:
        if "model" in data:
            model = data["model"]
            if model not in CHOICES:
                raise ValueError("Choose a supported local vision model.")
            if _status["state"] == "running":
                raise ValueError("A model download is already running.")
            _cancel.clear()
            _status.clear()
            _status.update(model=model, state="running", completed=0, total=0)
            threading.Thread(target=_pull, args=(model,), daemon=True).start()
        elif data.get("cancel") is True:
            _cancel.set()
        return _status.copy()
