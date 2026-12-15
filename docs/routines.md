# Teach Open Dive a routine

[Get a starter routine](https://somsagar07.github.io/open-dive/routines/) · [See all 216 trials](../benchmarks/routine-scores.json) · [Run Open Dive](setup.md)

Say you make a folder, add a planning task and open Notes for every new project. You can teach that sequence once and give it a different name each time. Replaying it costs no model calls. Routines work in the five sandbox apps and can’t operate on your real files or desktop.

![Six starter routines in Open Dive](routines.png)

## Try it in a minute

1. In **Routines**, choose **Project kickoff**. The examples use fictional projects. Type your own project name.
2. Click **Preview changes**. Expand the list of changes to see the current and proposed values. Click a step to stop there, or leave the last step selected to include everything.
3. Choose **Apply**. Open Dive returns to the sandbox. Click **Undo** in the desktop toolbar to restore the state from before the replay. Any work you do afterward has its own undo steps.

![Previewing the three steps of a new project with a change summary](routine-preview.png)

## Record your own

Click **Teach** in the sandbox. Open Files, make a folder named Orchid, then open Tasks and add “Plan Orchid”. Use the apps manually or issue a sandbox command. **Undo** removes the last recorded change. Choose **Finish** when you’re ready.

Give your routine a name. The editor suggests a request based on your actions. You can change the wording, reorder steps, remove unnecessary clicks, or add a step. **Rewrite request from steps** replaces the current request. Review the result before saving.

To reuse the project name, find the folder step and choose **+ Input**. Replace “Orchid” with the input name `project`. This changes every matching occurrence in the request and step values to `{{project}}`. Check that the replacements make sense. The editor also accepts placeholders typed by hand. Use up to 10 different names, each starting with a lowercase letter and containing at most 24 lowercase letters, numbers or underscores.

Open Dive records up to ten actions. This matches the number of actions the sandbox planner can produce in one response. A routine can refer to an existing task in your sandbox. For comparisons, have it create the task first so it can run from an empty workspace.

## Share the template

Choose **Export JSON** to share a saved routine. To try someone else’s, select **Routines → Import JSON**, review every step and save it. Importing a file opens the editor. It never runs the steps. The [public examples](https://somsagar07.github.io/open-dive/routines/) use the same format.

The template contains its name, the request and every fixed step value. It excludes screenshots, audio, chat history, the starting desktop and values entered in the replay form. **Review the fixed text before sharing.** A name or note you leave in a recorded action will be in the file. The separate comparison export includes the filled request and model output.

Saved routines live in browser storage for the local address and port. Starting a new session resets the sandbox and leaves the library intact. Open a saved routine and select **Delete** to remove it. Unsaved edits, previews and comparison results are temporary.

## Compare local models

Choose **Compare models**, select the models and click **Run comparison**. Each model receives the expanded request with an empty sandbox. The saved steps, current workspace, custom instructions and recent conversation stay out of its prompt. Quick commands is a rule-based baseline you can try without installing a model.

The grader simulates the saved steps and the proposed plan separately. Different plans can pass if the resulting states match. We check the open app, folder and note order, task order and completion, calculator expression and result, and wallpaper. We ignore spaces in calculator expressions. Malformed output or invalid actions fail the attempt. Expand a row to see what differed.

### How the examples scored

Nine local models each tried four examples per routine. The [public gallery](https://somsagar07.github.io/open-dive/routines/) shows the input, steps and outcome for every example.

| Model | Passed out of 24 | Median inference time |
|---|---:|---:|
| Qwen3 1.7B | 24 | 187 ms |
| Qwen3 VL 2B | 24 | 199 ms |
| LLaVA OneVision 7B | 24 | 431 ms |
| Qwen3 VL 8B | 24 | 487 ms |
| Phi-4 Mini | 20 | 291 ms |
| Qwen3 0.6B | 17 | 234 ms |
| SmolLM2 1.7B | 7 | 187 ms |
| SmolVLM2 500M | 0 | 97 ms |
| Qwen3 VL 4B | 0 | 970 ms |

For example, on [Trip checklist](https://somsagar07.github.io/open-dive/routines/#trip-checklist) Qwen3 0.6B added “Pack charger” and marked it complete. It left out “Check tickets”. Qwen3 VL 4B returned invalid JSON on all 24 attempts in this run. A different prompt or decoding strategy could change these results.

These are small, repeated examples of text planning. Use the [broader leaderboard](https://somsagar07.github.io/open-dive/) to judge more varied tasks. The times include failed calls and exclude loading, warm-up, replay and grading. We used one Linux machine with an RTX 4090. After the run we corrected the grader to ignore spacing in calculator expressions and rescored the same outputs. That changed 24 grades. The [raw report](../benchmarks/routine-scores.json) includes the original proposed plans, per-attempt times, errors and model revisions. When parsing fails, the report contains an empty plan and the reason.

To repeat the comparison from the repository root, [install local models](setup.md#local-models) and run the following commands. Leave out `--model` to try every eligible installed model.

```bash
python -m benchmarks.routines --model Qwen/Qwen3-1.7B --out my-scores.json
python -m unittest tests.test_routines -v
```

## Control what a model sees on your real desktop

**Settings → Model view** is separate from the sandbox. **Full display** is the default. **Active window** blacks out everything outside the focused window rectangle. **Window with margins** also hides a percentage of each edge, up to 45% per side. For example, use a left margin to exclude a sidebar. The diagram illustrates the remaining rectangle. The setting applies to the next task.

The panel still captures the full display locally for focus and scene checks. It masks pixels before resizing and encoding the model’s images, including each frame of a comparison. A proposed click or drag outside the visible rectangle pauses the task. Keyboard actions can still affect the focused app. Content inside the rectangle remains visible, including pop-ups from other apps. A window that moves or resizes can bring previously hidden information into view. Keep sensitive apps closed.

The [10 checks](https://somsagar07.github.io/open-dive/routines/#view-checks) ran on a disposable Linux display. In each restricted view we compared the outgoing image and both frames of a comparison against expected pixels, then checked that an out-of-bounds click and drag were blocked. Repeat with Tk, Xvfb and the [desktop dependencies](setup.md#platform-setup) installed.

```bash
python -m tests.window_view --xvfb /usr/bin/Xvfb --out my-window-checks.json
```
