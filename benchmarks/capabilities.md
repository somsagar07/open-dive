# What can my model do?

[Compare capabilities](https://somsagar07.github.io/open-dive/capabilities/) · [Check the app controls](https://somsagar07.github.io/open-dive/capabilities/#controls) · [Score table](https://somsagar07.github.io/open-dive/capabilities/capabilities.csv)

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

[Model grader](../opendive/capabilities.py) · [Control checks](../tests/measure_controls.py) · [Publish a local copy of the results](../leaderboard/README.md)
