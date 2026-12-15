# Open Dive for Mac

Download the build for your Mac running **macOS 14 Sonoma or later**. Check Apple menu → About This Mac. A chip starting with M uses the Apple Silicon build. An Intel processor uses the Intel build.

[Apple Silicon download](https://github.com/somsagar07/open-dive/releases/download/v0.5.0-macos/Open-Dive-macOS-arm64.zip) · [Intel download](https://github.com/somsagar07/open-dive/releases/download/v0.5.0-macos/Open-Dive-macOS-x86_64.zip) · [Release and checksums](https://github.com/somsagar07/open-dive/releases/tag/v0.5.0-macos)

## Get started

1. Unzip the download, move **Open Dive.app** to Applications and open it. The app adds an **Open Dive** menu to the menu bar and opens the workspace in your default browser. No separate Python installation is needed.
2. Try **Open Notes** in the sandbox. Quick commands and English dictation work immediately. The browser asks for microphone permission only when you start voice input.
3. For real desktop tasks, [install and open Ollama for Mac](https://ollama.com/download/mac). In the Open Dive menu, choose **Mac Setup… → Refresh**, choose a vision model and click **Download**. Existing local Ollama models appear under **Models**. The download uses the local Ollama service and requires internet access.
4. In **Mac Setup**, click **Set up** next to the permissions you need. Enable **Open Dive** in System Settings → Privacy & Security. After changing permissions, choose **Quit Open Dive** from the menu bar and reopen it. Closing the browser tab leaves the menu bar app running.
5. Choose **Sandbox desktop → My computer → Review**. Open a blank document in TextEdit on the primary display. Send **Type Hello into the focused field**. Click Start in the panel and switch to TextEdit within four seconds. Check the proposed action and approve it. Press Esc to stop.

The preview builds have local ad hoc signatures. They have not been notarized by Apple. macOS may block the first launch. Verify the ZIP against the published SHA-256 checksum before opening it. See [Apple's guidance for unidentified developers](https://support.apple.com/guide/mac-help/open-a-mac-app-from-an-unknown-developer-mh40616/mac) or [build from source](#build-the-app) if preferred. Keep system protections enabled.

![Open Dive Mac setup with a local vision model picker and desktop permissions](mac-setup.png)

## Try a routine

Choose **Open Dive → Open Workspace** in the menu bar, then **Routines → Project kickoff**. Type a project name and click **Preview changes**. Click **Apply** to create a folder, add a planning task and open Notes. Click **Undo** to reverse all three steps. This works in the sandbox without a model or Mac permissions.

Click **Teach** in the sandbox to [record a routine](routines.md) of your own. With local models installed, **Compare models** checks whether each one can reproduce your result from a written request.

## Quick Panel

Choose **Open Dive → Quick Panel** in the menu bar for a small floating workspace. Drag it by the title bar or resize it from an edge. With a local vision model installed, try **Ask** and type “Circle the Save button.” Click Start and focus the target app. Hiding the panel stops its task and microphone. The panel and your browser keep separate preferences and histories.

**Quick Panel Shortcut** is off by default. Choose **Control + Option + Space**, **Control + Option + D** or **Control + Option + J** to show or hide the panel while Open Dive is running. The global shortcut may need Accessibility and can overlap another app’s shortcut. Use the menu if a key combination doesn’t work. Inside the workspace, **⌘D** toggles Live voice. Confirm **Start listening** the first time.

## Permissions and controls

| Access | Used for |
|---|---|
| [Screen Recording](https://support.apple.com/guide/mac-help/control-access-to-screen-and-system-audio-recording-mchld6aa7d23/mac) | Read the primary display in Ask, Review, Guide and Auto using ScreenCaptureKit. System audio is unused. |
| Input Monitoring | Detect Esc, F6, F7, F8 and manual takeover while the desktop panel is running. |
| Accessibility | Post keyboard and mouse input for Review and Auto. Ask and Guide send no input. The [optional shortcut](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/EventOverview/MonitoringEvents/MonitoringEvents.html) listens for a key combination while other apps have focus. |
| Microphone | Dictation and Live voice. The browser and the Quick Panel may ask separately. Audio goes to the local app for transcription. |

The sandbox and synthetic benchmarks need no desktop permissions. In **Guide**, perform each step yourself and press **F7** to advance. In **Review**, inspect each step before approving it. **Auto** is experimental and can send up to ten inputs. Use a disposable document and keep sensitive windows closed. The screen and focus checks can miss mistakes.

For real desktop tasks, choose **Settings → Model view → Active window** to hide the rest of the screen from the model. **Window with margins** can also hide a sidebar. Open Dive still captures the full display locally. Pop-ups over the visible area can appear in the image, and the setting doesn’t limit keyboard actions. [See how the mask works](routines.md#control-what-a-model-sees-on-your-real-desktop).

**F8** pauses or resumes. Use **Fn** with function keys if they normally control media. Press **Esc** or choose **Stop Desktop Session** from the Open Dive menu to end a task. Keep the whole target window on the primary display. A change of display or focus can interrupt a task.

In Ask, **F7** compares the previous screen to a new one. **F6** switches from Ask or Guide to Review and requires a fresh Start. To [work across two windows](setup.md#desktop-modes-and-controls), start in Review or Auto and enable pairing in Settings. Choose two different apps. macOS may bring a different window of the same app forward, which can pause the task.

## Models and benchmarks

To try [Projects and Screen runs](../benchmarks/endurance.md), [run from source](setup.md) on your Mac. You can also [explore the long runs online](https://somsagar07.github.io/open-dive/#projects) without installing anything.

The 0.5.0 preview includes 132 simulated tasks, [44 focused capability cases](https://somsagar07.github.io/open-dive/capabilities/) and [six starter routines](https://somsagar07.github.io/open-dive/routines/). You can [browse the public leaderboard](https://somsagar07.github.io/open-dive/) and replay attempts before downloading a model. The four Writer tasks have their own scores.

- The app includes [whisper.cpp](https://github.com/ggml-org/whisper.cpp) with [Whisper Tiny English Q5_1](https://huggingface.co/ggerganov/whisper.cpp) for offline speech. The build verifies the model and runtime source hashes. The app sends audio to the bundled executable via an in-memory pipe.
- The app uses local [Ollama](https://docs.ollama.com/macos) at `127.0.0.1:11434` for model inference. Built-in downloads include [Qwen3-VL](https://ollama.com/library/qwen3-vl) 2B, 4B and 8B. Disk and memory requirements vary. If performance is poor, try a smaller model.
- **Benchmarks** runs Basics, Workflows, Targeting and Interactive on your Mac. Choose **Capabilities** to try one group of four cases at a time. The Writer tab displays the reference results. Rerunning the [Writer pilot](../benchmarks/writer.md) requires its isolated Linux environment.
- The Mac app uses a loopback server, normally at `http://127.0.0.1:8734`. If that port is busy, the app picks a free port. Use **Open Workspace** in the menu bar to open the correct address. Browser preferences are specific to the port.

## Build the app

Use a Mac with Xcode Command Line Tools, CMake and a Tk-enabled Python 3.12. Run the following from the repository root on the target architecture.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r macos/requirements.txt pyinstaller==6.22.3
python -m unittest discover -s tests -v
./macos/build.sh
open "dist/Open Dive.app"
```

The script downloads pinned dependencies, builds Whisper, bundles the web UI, Python runtime, native desktop helper and benchmark reports, signs the app locally and tests the extracted ZIP. Output is in `dist/`. The [build workflow](../.github/workflows/macos.yml) runs on Apple Silicon and Intel macOS hosts. The checks exercise the menu, server, Quick Panel in WebKit, desktop helper startup, synthetic image conversion, sandbox and transcription of prerecorded speech without recording the runner's display or sending desktop input. The microphone, global shortcut and full desktop session still need testing on a Mac with the permissions above.

## Run the source edition

For the source edition with Ollama, use the same virtual environment and `./run.sh`. Grant permissions to the launching terminal or Python process. To use local Transformers on Apple Silicon, install `requirements.txt` and follow the [model and voice instructions](setup.md#transformers). The loader selects Metal when PyTorch reports MPS is available. Use `OPENDIVE_DEVICE=cpu ./run.sh` to fall back to CPU for incompatible models. The prebuilt app uses Ollama for vision and text.
