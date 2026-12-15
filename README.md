# Open Dive

A local, MIT-licensed computer assistant inspired by [OpenAI’s Skydive announcement](https://openai.com/index/meet-skydive/). Choose an open-weight model, speak or type a task, and compare models on repeatable tests.

[Real Writer results](benchmarks/writer.md) · [Benchmark results for nine models](benchmarks/README.md) · [CSV summary](benchmarks/summary.csv) · [Raw results](benchmarks/local.json)

![Open Dive workspace with a sandbox desktop and its agent](docs/workspace.png)

## Start here

**macOS 14 or newer** · Download [Open Dive for Apple Silicon](https://github.com/somsagar07/open-dive/releases/download/v0.3.0-macos/Open-Dive-macOS-arm64.zip) or [Open Dive for Intel](https://github.com/somsagar07/open-dive/releases/download/v0.3.0-macos/Open-Dive-macOS-x86_64.zip). The menu bar app includes offline English voice. Open **Mac Setup** for local Ollama models and permissions. These preview builds are ad hoc signed and have no Apple notarization. See the [Mac installation guide](docs/macOS.md).

From this directory, run `./run.sh` and visit [Open Dive](http://127.0.0.1:8734). Use `./run.sh --port 9010` to choose a different port. The launcher prefers the project’s `.venv`. On Windows, use `run.cmd` or `python -m opendive serve`.

Try **Create a folder named Trip, then open Notes**. You can click any dock icon and use the apps manually. Click the microphone once to record and again to end recording. Review the transcript before sending. Use the model menu above the chat to switch models.

- **Sandbox desktop** is a temporary virtual workspace. Files, Notes, Tasks, Calculator and Appearance share structured state. Folders and notes exist only inside this tab. Undo reverses the last change. Reloading clears the workspace.
- **My computer** uses a local vision model on your desktop. Select it from the desktop menu, choose Review, Guide or Auto and send a task. Start in the native window, then switch to the target app within four seconds. Start with a disposable document.
- **Benchmarks** lets you select models, run a suite, inspect individual failures and export JSON. The app keeps your last run for each suite separately from the supplied reference results. Open a visual task to replay the screens and click locations.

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

The loader discovers supported safetensors snapshots in the Hugging Face cache or in `.models/<repository-name>`. The catalog supports Qwen3 0.6B and 1.7B, SmolLM2 1.7B, Phi-4 Mini, Qwen3-VL 2B, 4B and 8B, SmolVLM2 500M and [LLaVA OneVision 7B](https://huggingface.co/llava-hf/llava-onevision-qwen2-7b-ov-hf). See `opendive/models.py` to extend the catalog. Only one Transformers assistant is loaded at a time. It is released after about three idle minutes. Model weights have their own licenses.

### Optional offline voice input

Install the Transformers dependencies above. Run the following command from the project directory, then refresh the app.

```bash
hf download openai/whisper-tiny.en --include "*.json" --include "merges.txt" --include "model.safetensors" --local-dir .models/whisper-tiny.en
```

**Dictate** with the microphone button to review the text before sending. **Live voice** continuously listens after you click Start listening. It displays rolling partial transcripts and submits after about 0.7 seconds of silence. Say “pause”, “resume”, “stop” or “stop listening”. A new utterance pauses a running task while it is transcribed. A new desktop task still needs Start in the native panel. Nearby speech can trigger tasks. Use End live to close the microphone.

Each phrase is limited to about 30 seconds. The browser uses an AudioWorklet to send 16 kHz PCM to the loopback service. Local Whisper processes overlapping audio windows on the CPU while the vision model runs. Expect transcription delay on slower machines. The microphone requires a browser permission. Point `OPENDIVE_WHISPER` to another compatible local Whisper directory if desired.

### Desktop modes and controls

![Open Dive showing the desktop mode selector](docs/guide.png)

| Mode | What happens |
|---|---|
| Review, the default | Inspect a screenshot and approve one action at a time. |
| Guide | Follow markers and instructions over the target app. Do the step yourself, then press F7. The guide sends no simulated input. |
| Auto, experimental | Allow up to ten actions in the original window. A preview appears briefly before each input. Mouse movement or typing between inputs pauses the session. |

Press **F8** to pause or resume and **Esc** to end the session. Pause and Stop are also available in the browser. Press Enter with a new instruction to redirect. Redirecting clears the current plan and opens the native panel with the revised task. Pausing or stopping discards pending actions, even if inference finishes later. The panel also stops after 20 seconds without browser status checks.

Open Dive samples the display roughly four times per second during inference, tracks focus and scene changes, and takes a fresh screenshot before acting. It checks for visible changes after each action. A separate call to the same vision model assesses completion. Malformed responses, stale scenes and rejected completions can trigger up to two retries. This visual check can miss a failure or claim success incorrectly. Verify the result yourself.

Desktop actions include a click, one line of typing, scrolling, navigation keys and selected editing shortcuts. The focus and rectangle checks are best effort. Overlapping windows, animations, keyboard layouts, scaling, clicks or keystrokes can cause unexpected effects. **Keep sensitive apps closed. Use Review or Guide for real work.** Auto can make unintended edits or submit information. Stopping cannot undo a sent input.

### Platform setup

For source installs, use a Tk-enabled Python, install the dependencies for your platform and choose a vision model. The sandbox works without desktop permissions.

- **Linux X11**, tested on a disposable Xvfb display. Use Pillow with XCB support and install `python3-tk` on Ubuntu if needed. Wayland sessions use the sandbox.
- **Windows**, experimental. Use `py -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements.txt` and `run.cmd`. Use a non-elevated target app on the primary monitor.
- **macOS**. The [Mac setup guide](docs/macOS.md) covers the menu bar app, source installs, Apple Silicon acceleration and permission checks. Use the primary display. Function keys may need Fn.

The Mac workflow builds and exercises the archives on Apple Silicon and Intel. Desktop input with live macOS privacy grants still needs manual testing. Windows has mocked platform tests.

The panel captures the whole X11 display, which may span monitors, or the primary screen on Windows and macOS. The model sees a resized copy. Screens and recordings stay in memory. Preferences and the latest browser benchmark are in local storage. A log export may contain task text. The service binds to loopback and checks Host, Origin and a per-process request token. Use it on a trusted single-user workstation. Keep the port private.

## Benchmarks

**Real applications** · Five vision models attempted four [OSWorld Writer tasks](benchmarks/writer.md) each in real LibreOffice. Only 2 of 20 saved documents passed. Compare controller outcomes with the independent document graders in **Benchmarks → Writer**. The Linux runner requires Xvfb, bubblewrap, LibreOffice Writer and `requirements-osworld.txt`.

**Simulations** · 58 tasks · 9 open-weight models · 450 measured attempts on an NVIDIA GeForce RTX 4090. All models received 10 basic requests and 30 longer workflows. The five vision models also attempted 6 single-click tests and 12 interactive tasks.

[Full results and methodology](benchmarks/README.md) · [Timing and failure counts](benchmarks/summary.csv) · [Recorded actions and checkpoint revisions](benchmarks/local.json)

![Workflow results for all nine models](docs/benchmarks.png)

Qwen3-VL 8B finished 19 of 30 longer workflows and 5 of 12 interactive tasks. Phi-4 Mini led the text-only models with 15 of 30 workflows. Qwen3-VL 2B hit every isolated target and completed none of the interactive tasks. These are synthetic benchmarks. The evaluator never operates your computer.

Run a single suite or compare all installed models. The report command converts both CLI results and browser exports to CSV.

```bash
.venv/bin/python -m opendive benchmark --suite workflows --model Qwen/Qwen3-1.7B --model microsoft/Phi-4-mini-instruct --out comparison.json
.venv/bin/python -m opendive benchmark --suite interactive --out visual.json
.venv/bin/python -m opendive benchmark --out results.json
.venv/bin/python -m opendive.report results.json > results.csv
```

## Development

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip install playwright
.venv/bin/python -m tests.verify
.venv/bin/python -m tests.verify --xvfb /usr/bin/Xvfb
.venv/bin/python -m tests.verify --writer-model HuggingFaceTB/SmolVLM2-500M-Video-Instruct
```

Unit tests use Pillow for generated screen fixtures. Integration checks use a local Chrome installation. The optional Linux Xvfb checks direct all input to a disposable display. The voice check uses a prerecorded ALSA sample when installed. The live model check runs when Qwen3 1.7B is available. Screenshots from verification land in `.runs/`.

The UI is plain JavaScript and CSS in `opendive/web/`. The landscape and icons are generated locally. The Python server, model adapters, sandbox, evaluation and native control code are separate modules. There is no frontend build step.

[MIT license](LICENSE) · Independent project with no affiliation to OpenAI.
