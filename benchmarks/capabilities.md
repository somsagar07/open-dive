# What can my model do?

[Compare capabilities](https://somsagar07.github.io/open-dive/capabilities/) · [Click timing](https://somsagar07.github.io/open-dive/capabilities/#clicks) · [Check the app controls](https://somsagar07.github.io/open-dive/capabilities/#controls) · [Score table](https://somsagar07.github.io/open-dive/capabilities/capabilities.csv)

If you want to move a number from one window to another, start with [Two windows](https://somsagar07.github.io/open-dive/capabilities/#two-windows). Qwen3 VL 4B and 8B both carried the right number across all four examples. The 2B model read all four numbers when we asked directly, but failed all four transfers. Expand a row to see where the models went wrong.

## What we tested

Each group has four cases. Nine models tried the first three groups. Five of them accept images and tried the other eight groups too. That gives us **44 cases and 268 model attempts**. We used fixed prompts, preferences and synthetic screens. Personal settings and files never enter a benchmark.

| Group | What earns a pass |
|---|---|
| Custom instructions | Use a saved preference and leave the sandbox in the expected state. |
| Follow-up memory | Name a folder with the exact project name from the previous request. |
| Steering | Save the revised note and abandon the earlier folder request. |
| Screen answers | Read the requested ticket count on a project board. |
| Drawing locations | Return the right shape and a point inside the requested button. |
| Changes over time | Identify the project whose count changed between two frames. |
| Guide to action | Point to a control, then propose a click on it when asked to “click it”. |
| Two windows | Propose switching from board A to notes B, then type the exact count in B. |
| Drag and drop | Start on the correct card and end inside the specified zone. |
| Reaction · full | Pick the correct button on a 960 × 600 image in one call. |
| Reaction · fast | Pick the same button on an 800 × 500 image in one call. |

These are **development checks**. We used these examples to improve prompts, including how to carry a value into another window, then reran all eligible models. Several cases vary only a name or a button. A model can do well here and struggle on a new layout. For example, Qwen3 VL 8B passed 44 of 44 here, 14 of 28 on [interactive tasks](https://somsagar07.github.io/open-dive/#interactive/qwen3-vl-8b) and 1 of 4 in [LibreOffice Writer](writer.md). We keep the [1,000 original attempts](README.md) separate.

The median includes failures and sums the timed model calls for each attempt. A failure at step one can be faster than a complete two-step answer. Model loading, fixture rendering, cursor movement, speech and human review are excluded. Compare reaction times only alongside accuracy. The [model report](capabilities.json) includes individual calls, total inference time in `ms`, elapsed case time in `wall_ms`, package versions and checkpoint revisions. We used one Linux machine with an NVIDIA GeForce RTX 4090.

## How long until a click arrives?

In [40 additional trials](reaction.csv), we ran the five vision models against a native Tk window on a private Linux display. The target appeared in one of four positions across two layouts. We ran each screen at Full and Fast detail, alternating which came first. Action speed stayed at Balanced. We used the same RTX 4090 and checkpoints as above.

| Model | Full detail hits | Median time to hit | Fast detail hits | Median time to hit |
|---|---:|---:|---:|---:|
| Qwen3 VL 8B | 4/4 | 1.62 s | 4/4 | 1.53 s |
| Qwen3 VL 2B | 3/4 | 1.28 s | 4/4 | 1.28 s |
| Qwen3 VL 4B | 3/4 | 1.42 s | 3/4 | 1.38 s |
| LLaVA OneVision 7B | 0/4 | — | 0/4 | — |
| SmolVLM2 500M | 0/4 | — | 0/4 | — |

We started the clock after the test window drew the buttons. Open Dive captured the 1200 × 750 display, optionally scaled the image to 800 × 500, ran the model, showed its 700 ms preview, rechecked the target and moved the pointer. Timing stopped when the window received the mouse release. The test used the native Auto controller with an in-process queue and allowed one decision per screen. It excluded loading the model, the user countdown and the separate check for task completion.

The [timing table](https://somsagar07.github.io/open-dive/capabilities/#clicks) gives medians for hits only. Of 40 trials, 21 hit, eight missed, ten returned invalid responses and one paused. A quick invalid response earns no time on the leaderboard. The button targets are large and static. Expect different results for small controls, moving windows and other hardware.

## What the app did

The [control report](controls.json) records **37 passes in 39 checks**. We used a disposable X11 display with test windows, scripted action proposals, headless Chrome, synthesized speech and Whisper Tiny English. The checks cover taking over, redirecting, approving an action, drawing and clearing marks, switching windows, settings, voice input, shortcut matching and the compact layout. Each timed check is a single measurement.

- Typing nine characters took 593 ms at Deliberate, 189 ms at Balanced and 45 ms at Fast.
- Whisper matched four of six short phrases after normalizing punctuation and case. It heard “Open Cal Curator” for “Open calculator” and “Rizzoom” for “Resume”. Use the buttons or keyboard if a voice command fails.
- In one longer prerecorded request, Notes appeared in the sandbox before transcription finished. A preview can be wrong. Actual desktop control waits for a finished request and a manual start.

The shortcut test checks software key matching. These measurements don’t establish microphone quality, system permissions, shortcut delivery on a physical Mac or safety on unfamiliar apps. The [Mac build checks](../docs/macOS.md#build-the-app) run separately.

## Try it yourself

In **Benchmarks → Capabilities**, choose a group and an installed model. Click **Run 4 cases**. Expand a row to inspect the responses or use **Export JSON**.

For a full run, [install the dependencies and models](../docs/setup.md#local-models). Use `--model` more than once to compare models, or leave it out to run all eligible installed models.

```bash
python -m opendive models
python -m opendive.capabilities --model Qwen/Qwen3-VL-8B-Instruct --out my-results.json
```

To reproduce the control checks on Linux, install Tk, Chrome, Xvfb, eSpeak NG, the project requirements and [local English voice input](../docs/setup.md#optional-offline-voice-input). The test runner creates its own display and feeds generated speech to the browser.

```bash
python -m pip install playwright numpy
python -m tests.measure_controls --xvfb /usr/bin/Xvfb --speech /usr/bin/espeak-ng --out my-controls.json
```

For click timing, use Linux with Tk, Xvfb, a vision model and the project dependencies. The runner opens a fresh display, checks a known hit and miss, then tests the installed vision models. Add `--check` for calibration alone or `--model` to select one model.

```bash
python -m benchmarks.reaction --xvfb /usr/bin/Xvfb --out my-clicks.csv
```

[Model grader](../opendive/capabilities.py) · [Click timing runner](reaction.py) · [Control checks](../tests/measure_controls.py) · [Publish a local copy of the results](../leaderboard/README.md)
