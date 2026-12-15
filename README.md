# Open Dive

A local, MIT-licensed computer assistant inspired by [OpenAI’s Skydive announcement](https://openai.com/index/meet-skydive/). Choose an open-weight model, speak or type a task, and compare models on repeatable tests.

![Open Dive workspace with a sandbox desktop and its agent](docs/workspace.png)

## Start here

From this directory, run `./run.sh` and visit [Open Dive](http://127.0.0.1:8734). Use `./run.sh --port 9010` to choose a different port. The launcher prefers the project’s `.venv`. On Windows, run `python -m opendive serve`.

Try **Create a folder named Trip, then open Notes**. You can click any dock icon and use the apps manually. Click the microphone once to record and again to end recording. Review the transcript before sending. Use the model menu above the chat to switch models.

- **Sandbox desktop** is a temporary virtual workspace. Files, Notes, Tasks, Calculator and Appearance share structured state. Folders and notes exist only inside this tab. Undo reverses the last change. Reloading clears the workspace.
- **My computer** uses a vision model on a Linux X11 desktop. Select this mode from the desktop menu. Send a task, review it in the native window, click Start, then switch to the target window in four seconds. Each proposed action includes a screenshot preview. Check the target and approve one step or press Escape to stop. Begin with a disposable document.
- **Benchmarks** lets you select models, run a suite, inspect individual failures and export JSON. The supplied reference run is labeled separately from new measurements.

The sandbox supports pause and resume, manual takeover and redirection with a new task. Escape stops pending steps. A model request already in progress can finish computing after you stop. Its sandbox response is discarded.

## Install on another machine

Python 3.11–3.13 is recommended. The web UI and built-in **Quick commands** work with the Python standard library. Quick commands uses pattern matching, for example `Open Notes` or `Calculate 45 * 7`. It is excluded from model comparisons. The source archive excludes weights and environments.

### Option 1 · Ollama

Start [Ollama](https://ollama.com/) on its default local port. For example, install [Qwen3-VL](https://ollama.com/library/qwen3-vl) with `ollama pull qwen3-vl:4b`. Open Dive queries local models at `127.0.0.1:11434` and uses the [chat API](https://docs.ollama.com/api/chat). Select **Models → Refresh** after installing models. For visual benchmarking install `Pillow>=10.1`. Use locally hosted weights and a trusted local server. Models reported as remote or tagged as cloud are skipped.

### Option 2 · Transformers

Use a virtual environment and a PyTorch build compatible with your machine. CPU inference is supported and can be slow, especially for larger models.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
hf download Qwen/Qwen3-1.7B
hf download Qwen/Qwen3-VL-2B-Instruct
python -m opendive models
./run.sh
```

The loader discovers supported safetensors snapshots in the Hugging Face cache or in `.models/<repository-name>`. Its catalog includes Qwen3 0.6B and 1.7B, Qwen3-VL 2B and 4B, and [LLaVA OneVision 7B](https://huggingface.co/llava-hf/llava-onevision-qwen2-7b-ov-hf). See `opendive/models.py` to extend the catalog. Only one Transformers assistant is loaded at a time. It is released after about three idle minutes. Model weights have their own licenses.

### Optional offline voice input

Install the Transformers dependencies above. Run the following command from the project directory, then refresh the app.

```bash
hf download openai/whisper-tiny.en --include "*.json" --include "merges.txt" --include "model.safetensors" --local-dir .models/whisper-tiny.en
```

Chrome records up to 30 seconds at a time. Audio is decoded in the browser and transcribed by local English Whisper. The microphone requires a browser permission. Point `OPENDIVE_WHISPER` to another compatible local Whisper directory if desired.

### Desktop requirements and limits

Real desktop control currently requires Linux X11, Tk, Pillow with XCB support, pynput, python-xlib and a vision-capable model. On Ubuntu, install `python3-tk` if your Python installation lacks Tk. The Python packages are in `requirements.txt`. Other desktop platforms can use the web sandbox.

The desktop loop works one screenshot at a time. Each task is capped at ten approved actions. It supports single clicks, one-line typing, scrolling and a small set of navigation keys. It uses a global Escape listener while the native panel is open. Focus and screen-change checks can interrupt a session, including on animated pages. A mouse click, key or typed string can have real consequences. Avoid sensitive screens and review every proposal. Close the native panel or press Escape before leaving a session.

The panel captures the entire X11 display, which may span monitors. The model sees a resized copy. Screens and recordings are processed in memory. Open Dive does not write them to disk. Preferences and the latest browser benchmark are in local storage. A log export may contain task text. The service binds to loopback and checks Host, Origin and a per-process request token. Use it on a trusted single-user workstation. Keep the port private.

## Benchmark methodology

![Benchmark selection and results](docs/benchmarks.png)

The [recorded GPU run](benchmarks/local.json) used Linux, an NVIDIA GeForce RTX 4090, PyTorch 2.11.0 and Transformers 5.5.0. Each applicable case ran once per model. Medians include input processing and generation. They exclude loading weights, rendering actions, speech and human review. First-generation overhead can affect these measurements.

| Model | Sandbox | Median | Visual clicks | Median |
| --- | ---: | ---: | ---: | ---: |
| Qwen3 1.7B | 10/10 | 110 ms | — | — |
| Qwen3 0.6B | 7/10 | 128 ms | — | — |
| Qwen3-VL 2B | 9/10 | 117 ms | 6/6 | 197 ms |
| LLaVA OneVision 7B | 10/10 | 233 ms | 0/6 | 899 ms |

**Sandbox tasks** supply the same instructions and structured state to every planner. Each plan is validated and applied to an independent state. Grading checks the complete final state, allowing equivalent calculator expressions. **Visual targeting** uses six generated file manager screenshots with different button placements. The predicted point must fall inside the requested button. The evaluator never sends real desktop input.

The tests are small and synthetic. They measure these specific cases only. They do not measure full application workflows, continuous speech or performance on OSWorld. See `opendive/benchmark.py` for all cases, scoring and target geometry.

```bash
.venv/bin/python -m opendive benchmark --out results.json
.venv/bin/python -m opendive benchmark --suite sandbox --model Qwen/Qwen3-0.6B --model Qwen/Qwen3-1.7B --out comparison.json
.venv/bin/python -m opendive benchmark --suite vision --out visual.json
```

## Development

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip install playwright
.venv/bin/python -m tests.verify
.venv/bin/python -m tests.verify --xvfb /usr/bin/Xvfb
```

Unit tests use Pillow for generated screen fixtures. Integration checks use a local Chrome installation. The optional Linux Xvfb checks direct all input to a disposable display. The voice check uses a prerecorded ALSA sample when installed. The live model check runs when Qwen3 1.7B is available. Screenshots from verification land in `.runs/`.

The UI is plain JavaScript and CSS in `opendive/web/`. The landscape and icons are generated locally. The Python server, model adapters, sandbox, evaluation and native control code are separate modules. There is no frontend build step.

[MIT license](LICENSE) · Independent project with no affiliation to OpenAI.
