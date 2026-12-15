"""Inference is local only. One weight set is held at a time."""
import base64
import gc
import importlib.util
import io
import json
import os
from pathlib import Path
import threading
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent.parent
SPEECH = Path(os.getenv("OPENDIVE_WHISPER", ROOT / ".models" / "whisper-tiny.en"))
CATALOG = [
    ("Qwen/Qwen3-1.7B", "Qwen3 1.7B", False),
    ("Qwen/Qwen3-0.6B", "Qwen3 0.6B", False),
    ("HuggingFaceTB/SmolLM2-1.7B-Instruct", "SmolLM2 1.7B", False),
    ("microsoft/Phi-4-mini-instruct", "Phi-4 Mini", False),
    ("Qwen/Qwen3-VL-2B-Instruct", "Qwen3 VL 2B", True),
    ("Qwen/Qwen3-VL-4B-Instruct", "Qwen3 VL 4B", True),
    ("Qwen/Qwen3-VL-8B-Instruct", "Qwen3 VL 8B", True),
    ("HuggingFaceTB/SmolVLM2-500M-Video-Instruct", "SmolVLM2 500M", True),
    ("llava-hf/llava-onevision-qwen2-7b-ov-hf", "LLaVA OneVision 7B", True),
]
OLLAMA = "http://127.0.0.1:11434"
LOCK = threading.Lock()
SPEECH_LOCK = threading.Lock()
_loaded = None
_voice = None
_last_use = 0


def snapshot(repo):
    cache = Path(os.getenv("HF_HUB_CACHE", Path(os.getenv(
        "HF_HOME", Path.home() / ".cache/huggingface")) / "hub"))
    path = cache / ("models--" + repo.replace("/", "--"))
    ref = path / "refs/main"
    folder = ROOT / ".models" / repo.split("/")[-1]
    if not folder.is_dir():
        if ref.is_file():
            folder = path / "snapshots" / ref.read_text().strip()
        elif (path / "snapshots").is_dir():
            folders = list((path / "snapshots").iterdir())
            if len(folders) != 1:
                return
            folder = folders[0]
        else:
            return
    index = folder / "model.safetensors.index.json"
    parts = set(json.loads(index.read_text())["weight_map"].values()) if index.is_file() else {"model.safetensors"}
    if all((folder / file).is_file() for file in parts | {"config.json", "tokenizer.json"}):
        return folder


def ollama(route, data=None, timeout=1):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args):
            return None
    req = urllib.request.Request(OLLAMA + "/api/" + route,
                                 data=json.dumps(data).encode() if data else None,
                                 headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        raise ValueError("Ollama: " + exc.read(500).decode(errors="replace")) from exc


def available():
    result = []
    if all(importlib.util.find_spec(pkg) for pkg in ("torch", "transformers")):
        for repo, label, vision in CATALOG:
            if snapshot(repo):
                result.append(dict(id=repo, name=label, vision=vision, provider="Transformers"))
    try:
        for item in ollama("tags", timeout=0.5)["models"]:
            name = item["name"]
            if "cloud" in name.lower() or item.get("remote_host"):
                continue
            try:
                info = ollama("show", {"model": name})
                if info.get("remote_host") or info.get("remote_model"):
                    continue
                caps = info.get("capabilities", ["completion"])
                if "completion" in caps:
                    result.append(dict(id="ollama/" + name, name=name,
                                       vision="vision" in caps, provider="Ollama"))
            except (OSError, ValueError):
                continue
    except (OSError, ValueError, KeyError):
        pass
    result.append(dict(id="rules", name="Quick commands", vision=False, provider="Built-in"))
    return result


def unload():
    global _loaded
    if _loaded:
        _loaded = None
        gc.collect()
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


def release_idle():
    while True:
        time.sleep(30)
        with LOCK:
            if time.monotonic() - _last_use > 180:
                unload()


def load(repo):
    global _loaded
    if _loaded and _loaded[0] == repo:
        return _loaded[1:]
    unload()
    is_vision = next(visual for name, _, visual in CATALOG if name == repo)
    path = snapshot(repo)
    if not path:
        raise ValueError("Model weights unavailable. Refresh Models and choose a local model.")
    import torch
    from transformers import AutoModelForCausalLM, AutoModelForImageTextToText, AutoTokenizer, AutoProcessor
    target = "cuda" if torch.cuda.is_available() else "cpu"
    if target == "cpu":
        torch.set_num_threads(min(8, os.cpu_count() or 1))
    proc = (AutoProcessor if is_vision else AutoTokenizer).from_pretrained(
        path, local_files_only=True, trust_remote_code=False)
    cls = AutoModelForImageTextToText if is_vision else AutoModelForCausalLM
    dtype = torch.bfloat16 if target == "cuda" and torch.cuda.is_bf16_supported() else (
        torch.float16 if target == "cuda" else torch.float32)
    net = cls.from_pretrained(path, dtype=dtype, local_files_only=True, use_safetensors=True,
                              trust_remote_code=False, device_map={"": target}).eval()
    _loaded = (repo, proc, net, is_vision)
    return _loaded[1:]


def generate(model, prompt, image=None, limit=192):
    global _last_use
    with LOCK:
        try:
            if model.startswith("ollama/"):
                unload()
                msg = {"role": "user", "content": prompt}
                if image is not None:
                    buf = io.BytesIO()
                    image.save(buf, "PNG")
                    msg["images"] = [base64.b64encode(buf.getvalue()).decode()]
                data = dict(model=model[7:], messages=[msg], stream=False, format="json",
                            options=dict(temperature=0, num_predict=limit, seed=42))
                if "qwen3" in model.lower():
                    data["think"] = False
                start = time.perf_counter()
                reply = ollama("chat", data, timeout=180)
                ms = (time.perf_counter() - start) * 1000 - reply.get("load_duration", 0) / 1e6
                return reply["message"]["content"], max(0, round(ms, 1))
            proc, net, vision = load(model)
            import torch
            start = time.perf_counter()
            content = prompt
            if vision:
                content = [{"type": "text", "text": prompt}]
                if image is not None:
                    content.insert(0, {"type": "image", "image": image})
            messages = [{"role": "user", "content": content}]
            template_options = {"enable_thinking": False} if model.startswith("Qwen/Qwen3-") and not vision else {}
            inputs = proc.apply_chat_template(messages, add_generation_prompt=True, tokenize=True,
                                              return_dict=True, return_tensors="pt", **template_options)
            inputs = {k: v.to(net.device, dtype=net.dtype if v.is_floating_point() else v.dtype)
                      for k, v in inputs.items()}
            with torch.inference_mode():
                out = net.generate(**inputs, max_new_tokens=limit, do_sample=False)
            text = proc.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True)
            return text, round((time.perf_counter() - start) * 1000, 1)
        finally:
            _last_use = time.monotonic()


def transcribe(data):
    global _voice
    if not (SPEECH / "config.json").exists():
        raise ValueError("Install Whisper with the command in Settings to use voice input.")
    import numpy as np
    import torch
    from transformers import WhisperProcessor, WhisperForConditionalGeneration
    audio = np.frombuffer(data, dtype="<i2").astype("float32") / 32768
    if not 3200 <= len(audio) <= 16000 * 30:
        raise ValueError("Record between 0.2 and 30 seconds.")
    with SPEECH_LOCK, torch.inference_mode():
        torch.set_num_threads(min(4, os.cpu_count() or 1))
        if np.max(np.abs(audio)) < .004:
            raise ValueError("No speech detected. Please try again.")
        if not _voice:
            _voice = (WhisperProcessor.from_pretrained(SPEECH, local_files_only=True),
                      WhisperForConditionalGeneration.from_pretrained(
                          SPEECH, local_files_only=True, use_safetensors=True).eval())
        proc, net = _voice
        batch = proc(audio, sampling_rate=16000, return_tensors="pt", return_attention_mask=True)
        return proc.batch_decode(net.generate(**batch, max_new_tokens=110), skip_special_tokens=True)[0].strip()
