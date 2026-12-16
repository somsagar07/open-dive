# Running Open Dive from source

[Project home](../README.md) · [Mac app](macOS.md) · [Leaderboard](https://somsagar07.github.io/open-dive/)

From this directory, run `./run.sh` and visit [Open Dive](http://127.0.0.1:8734). Use `./run.sh --port 9010` to choose a different port. The launcher prefers the project’s `.venv`. On Windows, use `run.cmd` or `python -m opendive serve`.

Try **Create a folder named Trip, then open Notes**. You can click any dock icon and use the apps manually. Click the microphone once to record and again to end recording. Review the transcript before sending. Use the model menu above the chat to switch models.

- **Sandbox desktop** is a temporary virtual workspace. Files, Notes, Tasks, Calculator and Appearance share structured state. Folders and notes exist only inside this tab. Undo reverses the last change. Reloading clears the workspace.
- **My computer** uses a local vision model on your desktop. Select it from the desktop menu, choose Ask, Review, Guide or Auto and send a task. Click Start in the native window, then switch to the target app within four seconds. Start with a disposable document.
- **Benchmarks** lets you select models, run a suite, inspect individual failures and export JSON. The app keeps your last run for each suite separately from the supplied reference results. Open a visual task to replay the screens and click locations.

For [longer tests](../benchmarks/endurance.md), select **Projects** or **Screen runs** under **Benchmarks**. The **Cases** menu includes individual tasks, shorter runs and the longest cases. Use seed 0 to repeat the public examples or another number to try fresh data. The progress count updates as each model call finishes. If you stop, a call already in progress can finish. You can export completed cases from a partial run.

The sandbox supports pause and resume, manual takeover and redirection with a new task. Escape stops pending steps. A model request already in progress can finish computing after you stop. Its sandbox response is discarded.

Choose **Teach** to record up to ten sandbox actions. You can edit them, turn a value into an input, replay them without a model or compare models on your example. Saved routines persist in this browser after you start a new session. [Try the walkthrough](routines.md).

In **Settings → Custom instructions**, try “Use Notes for planning.” Open Dive stores up to 500 characters in this browser. Leave out secrets. A local model can use your last three requests in the current tab. The sandbox and real desktop have separate histories. **Clear remembered requests** clears this context and leaves your visible activity log intact. **New session** also clears the chat, log and sandbox. Your saved instructions remain until you edit them. Quick commands and benchmarks ignore personal instructions.

To compare specific skills, open **Benchmarks → Capabilities**. Pick a group and a model, then click **Run 4 cases**. The [benchmark guide](../benchmarks/capabilities.md) covers the expected answers, timing and control checks.

## Check your setup

In a source checkout, open **Models → Setup check**. The list tells you what Open Dive detects, including local models, speech files and desktop support. If you just installed a model, choose **Refresh**. On macOS the checks also read existing permission settings without requesting access.

Choose **Quick commands** and click **Preview plan**. You should see a Kyoto folder, a train note and a packing task. Repeat with an installed model. The preview grades the resulting state in an empty sandbox. It never opens your files, sends desktop input or changes the current workspace. This small check can confirm the model understands the command format. Try the longer benchmarks to see how well it follows through.

```bash
python -m opendive doctor
python -m opendive doctor --model rules
python -m opendive doctor --model Qwen/Qwen3-1.7B --json
```

Only `--model` starts a planner. A failed preview exits with code 1. Missing optional features still allow the sandbox to run.

## App notes

Go to **Settings → App notes**, select **Sandbox · Notes** and enter “Use short headings.” Open Notes, then ask an AI model to write a note. The app active at the start of the request determines which preference the planner receives. Switching apps inside a single sandbox plan takes effect on the next request.

For a desktop app, use **My computer → Ask**, switch to the target app and let Open Dive answer a question. Open Settings again. Apps detected in this tab appear in the list. Notes take effect on the next desktop session. Open Dive looks up the active app on each frame, including after a switch in paired mode.

App notes apply to all windows of an app, including all sites in a browser. Matching uses the Mac bundle ID, Windows executable name or Linux X11 window class. An unknown app gets no specific note. Apps can share names. Use these notes for style preferences, keep private data out of them and review the model’s actions. The text is stored in this browser. **Remove note** deletes it for future sessions. Global instructions and recent requests have their own settings. Benchmarks and the setup preview ignore personal instructions.

## Local models

Python 3.11–3.13 is recommended. The web UI and built-in **Quick commands** work with the Python standard library. Quick commands uses pattern matching, for example `Open Notes` or `Calculate 45 * 7`. It is excluded from model comparisons. The source archive excludes weights and environments.

### Ollama

Start [Ollama](https://ollama.com/) on its default local port. For example, install [Qwen3-VL](https://ollama.com/library/qwen3-vl) with `ollama pull qwen3-vl:4b`. Open Dive queries local models at `127.0.0.1:11434` and uses the [chat API](https://docs.ollama.com/api/chat). Select **Models → Refresh** after installing models. For visual benchmarking install `Pillow>=10.1`. Use locally hosted weights and a trusted local server. Models reported as remote or tagged as cloud are skipped.

### Local API

If you already have a local server with `GET /v1/models` and `POST /v1/chat/completions`, set its port before starting Open Dive. This example uses 1234. The integration is off by default.

```bash
export OPENDIVE_LOCAL_PORT=1234
python -m opendive models
python -m opendive serve
```

In PowerShell, use `$env:OPENDIVE_LOCAL_PORT = "1234"`. To enable images, set `OPENDIVE_LOCAL_VISION` to the exact model name returned by the server, without the `local/1234/` prefix. Separate multiple names with commas. Restart Open Dive after changing these settings. Models stay text-only until you opt in. A server requiring a bearer token can read it from the `OPENDIVE_LOCAL_TOKEN` environment variable on the Open Dive process.

Open Dive connects directly to `127.0.0.1` and rejects redirects. Use a server you control with local weights. A proxy listening on your computer could still forward prompts or screenshots elsewhere. Start with **Models → Preview plan** and inspect the result. For comparisons use the full ID from `python -m opendive models`, including the port. Local API timing includes any loading the server does during the request.

### Transformers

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

**Dictate** with the microphone button to review the text before sending. **Live voice** continuously listens after you click Start listening. It displays rolling partial transcripts and submits after about 0.7 seconds of silence. Say “pause”, “resume”, “stop” or “stop listening”. A new utterance pauses sandbox actions, Review or Auto while it is transcribed. A new desktop task still needs Start in the native panel. Nearby speech can trigger tasks. Use End live to close the microphone.

Press **⌘D** on Mac or **Ctrl+D** elsewhere while the workspace has focus to toggle Live voice. In an idle sandbox, say “Open Notes, then write a note saying pack the charger.” You may see Notes before you finish speaking. Only switches to the five sandbox apps can preview early. The preview is reversed before processing the finished request. Turn it off under **Settings → Preview spoken app switches**. Real desktop inputs always wait for the full instruction. Short phrases can be misheard, so keep the keyboard controls handy.

Each phrase is limited to about 30 seconds. The browser uses an AudioWorklet to send 16 kHz PCM to the loopback service. Local Whisper processes overlapping audio windows on the CPU while the vision model runs. Expect transcription delay on slower machines. The microphone requires a browser permission. Point `OPENDIVE_WHISPER` to another compatible local Whisper directory if desired.

### Desktop modes and controls

![Open Dive showing the desktop mode selector](guide.png)

| Mode | What happens |
|---|---|
| Ask | Get a short on-screen answer or a drawing. No clicks or typing. |
| Review, the default | Inspect a screenshot and approve one action at a time. |
| Guide | Follow markers and instructions over the target app. Do the step yourself, then press F7. The guide sends no simulated input. |
| Auto, experimental | Allow up to ten actions. A preview appears briefly before input. Mouse movement or typing between inputs pauses the session. Some steps still require approval. |

**Ask about a screen.** Try “Circle the Export button and explain what it does.” You can ask for a pointer, circle, underline, box, arrow or line. The mark is temporary. It sits over a copy of that part of the screen and doesn’t edit the document. Use **Clear marks**, click the × on the note, or say “Clear drawings.” Choose colors in Settings or say “Set marker color to blue” during the task. To go from Ask or Guide to Review, press **F6** or say “Do it for me.” Check the new request and click Start again. Each proposed input needs approval.

**Watch for a change.** In Ask, start with “Watch” or “When”, for example “Watch the project board and tell me which count changed.” Keep that window focused. Open Dive waits up to a minute for a visible change and compares two screenshots. Press **F7** to compare now or check again after an answer. An unrelated change can trigger the comparison. It can miss brief changes between samples.

**Use two windows.** In Settings, enable **Pair two windows in Review or Auto**. Try “Read the total in window A and type it in the focused field in window B.” Click Start and focus the first window. When prompted, click **Choose B in 4 seconds** and focus a different window. Open Dive returns to A. The pair lasts for that task. Use separate apps on a Mac because activating an app may raise a different window from the one you chose. A mismatch pauses the task. Dragging works within the active window.

Auto asks you to review switches, drags, typing in paired windows, Enter and proposals flagged by keyword checks. Those checks can miss risky actions. Use Review for anything that matters.

Press **F8** to pause or resume and **Esc** to end the session. Pause and Stop are also available in the browser. Press Enter with a new instruction to redirect. Redirecting clears the current plan and opens the native panel with the revised task. Pausing or stopping discards pending actions, even if inference finishes later. The panel also stops after 20 seconds without browser status checks.

**Action speed** changes preview length, pointer speed, typing and the delay after input. **Screen detail** changes what the model sees. Full fits a frame within 1400 × 900 and samples for changes about every 250 ms during inference. Fast fits it within 800 × 520 and checks about every 140 ms. Small text can become difficult to read. The local model receives selected screenshots, including a pair of frames for a comparison.

**Model view** controls which pixels reach the model. Select Active window or Window with margins to hide areas of the display before inference. The panel still captures the screen locally. Overlapping content inside the visible area can be seen. Keyboard input is unaffected. [Read about the limits and tests](routines.md#control-what-a-model-sees-on-your-real-desktop).

Open Dive tracks focus, takes a fresh screenshot before acting and checks for visible changes after each action. A separate call to the same vision model assesses completion. Malformed responses, stale scenes and rejected completions can trigger up to two retries. This visual check can miss a failure or claim success incorrectly. Verify the result yourself.

Desktop actions include a click, a drag, a paired window switch, one line of typing, scrolling, navigation keys and selected editing shortcuts. The focus and rectangle checks are best effort. Overlapping windows, animations, keyboard layouts, scaling, clicks or keystrokes can cause unexpected effects. **Keep sensitive apps closed. Use Review or Guide for real work.** Auto can make unintended edits or submit information. Stopping cannot undo a sent input.

### Platform setup

For source installs, use a Tk-enabled Python, install the dependencies for your platform and choose a vision model. The sandbox works without desktop permissions.

- **Linux X11**, tested on a disposable Xvfb display. Use Pillow with XCB support and install `python3-tk` on Ubuntu if needed. Wayland sessions use the sandbox.
- **Windows**, experimental. Use `py -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements.txt` and `run.cmd`. Use a non-elevated target app on the primary monitor.
- **macOS**. The [Mac setup guide](macOS.md) covers the menu bar app, source installs, Apple Silicon acceleration and permission checks. Use the primary display. Function keys may need Fn.

The Mac workflow builds and exercises the archives on Apple Silicon and Intel. Desktop input with live macOS privacy grants still needs manual testing. Windows has mocked platform tests.

The panel captures the whole X11 display, which may span monitors, or the primary screen on Windows and macOS. The model sees a resized copy. Screens and recordings stay in memory. Preferences and the latest browser benchmark are in local storage. A log export may contain task text. The service binds to loopback and checks Host, Origin and a per-process request token. Use it on a trusted single-user workstation. Keep the port private.

## Development

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m pip install playwright
.venv/bin/python -m tests.verify
.venv/bin/python -m tests.verify --xvfb /usr/bin/Xvfb
.venv/bin/python -m tests.window_view --xvfb /usr/bin/Xvfb
.venv/bin/python -m tests.verify --writer-model HuggingFaceTB/SmolVLM2-500M-Video-Instruct
```

Unit tests use Pillow for generated screen fixtures. Integration checks use a local Chrome installation. The optional Linux Xvfb checks direct all input to a disposable display. The voice check uses a prerecorded ALSA sample when installed. The live model check runs when Qwen3 1.7B is available. Screenshots from verification land in `.runs/`.

The UI is plain JavaScript and CSS in `opendive/web/`. The landscape and icons are generated locally. The Python server, model adapters, sandbox, evaluation and native control code are separate modules. There is no frontend build step.
