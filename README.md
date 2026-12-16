# Open Dive

**Tell your computer what to do. Pick the model that does it.** Open Dive is an open-source desktop assistant for local models. Speak or type a request, review the next click and take over at any time. You can use it without a subscription or paid API key.

**[Play against an 8B model](https://somsagar07.github.io/open-dive/play/)** · [Watch the 11-second demo](https://somsagar07.github.io/open-dive/demo/) · [Compare nine models](https://somsagar07.github.io/open-dive/) · [Download for Mac](docs/macOS.md) · [Run from source](#try-open-dive)

## Can you beat an 8B model?

Book a meeting, export a report and change three settings. You get six actions per task. After each one you can replay what Qwen3-VL 8B actually did. [Try the first three tasks in your browser](https://somsagar07.github.io/open-dive/play/#1). No install, sign-in or screen access.

The challenge uses the same instructions and grading as our desktop simulations. You get touch-friendly buttons. The models had to locate them in screenshots. Finish a set to see all five model scores and challenge a friend.

## What does the app do?

> Create a folder called Kyoto, save a note "Train at 9 AM", then add a task "Pack camera".

[![Qwen3 1.7B creates the Kyoto folder, saves the train time and adds a packing task in Open Dive’s sandbox](docs/kyoto.gif)](https://somsagar07.github.io/open-dive/demo/)

That’s Qwen3 1.7B running locally in the sandbox. It passed [all 24 short routine examples](https://somsagar07.github.io/open-dive/routines/) and [12 of 60 longer workflows](https://somsagar07.github.io/open-dive/models/qwen3-1-7b/#workflows). You can replay the mistakes and try the same tasks with another model.

Open Dive works with Ollama, supported Transformers models and [local Chat Completions servers](docs/setup.md#local-api). If the comparisons help you choose a model, [star the project](https://github.com/somsagar07/open-dive) to find it again.

## Try it safely

Start in the sandbox with “Create a folder called Trip, then add a task called Pack charger, then open Notes”. This works even before you download a model. Reloading the tab clears the temporary desktop.

With a local vision model, try **My computer → Ask** and say “Circle the Export button.” Open Dive can point things out without clicking. If you want it to take the next step, press **F6** and review the proposed action. Real desktop control is experimental. You can also [watch for a change or pair two windows](docs/setup.md#desktop-modes-and-controls).

## Teach it once

Do you always start a project by making a folder and adding the same few tasks? Click **Teach** in the sandbox and do it once. Choose **Finish**, replace the project name with an input and save the routine. Next time, enter a new name, preview the changes and apply as many steps as you want. One click undoes the replay. No model is needed to run the saved steps.

You can also turn your example into a private benchmark. Pick **Compare models** to see which local models can reproduce the result from your request alone. [Download a starter routine](https://somsagar07.github.io/open-dive/routines/) or read the [guide to recording and sharing templates](docs/routines.md).

On your real desktop, **Settings → Model view** lets you hide other areas of the display or trim a sidebar out of the model’s image. [See how the mask works and what stays visible](docs/routines.md#control-what-a-model-sees-on-your-real-desktop).

## Which model should I try?

For text tasks, [Phi-4 Mini](https://somsagar07.github.io/open-dive/models/phi-4-mini/) finished 21 of 60 workflows using 7.23 GiB of peak GPU memory in our run. If memory is tight, [Qwen3 1.7B](https://somsagar07.github.io/open-dive/models/qwen3-1-7b/) used 4.07 GiB and finished 12.

For screen tasks, [Qwen3-VL 8B](https://somsagar07.github.io/open-dive/models/qwen3-vl-8b/) finished half the interactive tests. The misses are worth watching. It picked the right time for [a Monday meeting](https://somsagar07.github.io/open-dive/#interactive/qwen3-vl-8b/13), then clicked Book without picking a day. On [the Tuesday request](https://somsagar07.github.io/open-dive/#interactive/qwen3-vl-8b/14), it got all three clicks right.

The same 8B model got **21 of 48 requests right** in [one long project](https://somsagar07.github.io/open-dive/#projects/qwen3-vl-8b/50). You can [see a missed deadline](https://somsagar07.github.io/open-dive/#projects/qwen3-vl-8b/2/2) in a shorter one. It found the cheapest quote, but that vendor needed six days. The order was due in three.

The [leaderboard](https://somsagar07.github.io/open-dive/) lets you look through **1,530 attempts across 202 tasks and nine models**. Try [Projects](https://somsagar07.github.io/open-dive/#projects) for work that changes across requests or [Screen runs](https://somsagar07.github.io/open-dive/#screen-runs) to watch a model process a queue of up to 20 forms. Click a colored square to see the exact request or screen.

[![Open Dive model leaderboard with workflow success rates, timing and GPU memory](docs/leaderboard.png)](https://somsagar07.github.io/open-dive/)

All nine models tried 130 text tasks. Five vision models also tried 68 screen tasks and four real LibreOffice Writer tasks. Only **2 of 20** Writer documents passed their checks. If you’re trying this on your own desktop, start with a disposable document and review each action.

For a narrower question, try the [capability tests](https://somsagar07.github.io/open-dive/capabilities/). Qwen3 VL 2B read the right number in all four examples but never got it into the other window. [See how the larger models did](https://somsagar07.github.io/open-dive/capabilities/#two-windows). The report covers 268 development attempts, [40 click trials](https://somsagar07.github.io/open-dive/capabilities/#clicks) and [39 app checks](https://somsagar07.github.io/open-dive/capabilities/#controls). We score each part separately.

[How we scored the runs](benchmarks/README.md) · [Long tasks](benchmarks/endurance.md) · [Writer pilot](benchmarks/writer.md) · [Core CSV](benchmarks/summary.csv) · [Long tasks CSV](benchmarks/endurance.csv)

## Try Open Dive

**On macOS 14 or later**, download the preview for [Apple Silicon](https://github.com/somsagar07/open-dive/releases/download/v0.5.0-macos/Open-Dive-macOS-arm64.zip) or [Intel](https://github.com/somsagar07/open-dive/releases/download/v0.5.0-macos/Open-Dive-macOS-x86_64.zip). The menu bar app includes offline English voice input. The builds are ad hoc signed and haven’t been notarized by Apple. The [Mac guide](docs/macOS.md) walks through first launch, model downloads and permissions.

**From source**, use Python 3.11–3.13. The sandbox has a small set of built-in commands you can try before downloading a model.

```bash
git clone https://github.com/somsagar07/open-dive.git
cd open-dive
python -m opendive serve
```

Open [127.0.0.1:8734](http://127.0.0.1:8734). If you use [Ollama](https://ollama.com/), run `ollama pull qwen3-vl:4b` and choose **Models → Refresh**. The [setup guide](docs/setup.md) covers Transformers, voice input, visual benchmarks and desktop controls on Linux, Windows and macOS.

From source, open **Models → Preview plan** to try a model on an empty workspace. **Setup check** shows what’s ready. You can [connect a local Chat Completions server](docs/setup.md#local-api) or add [instructions for individual apps](docs/setup.md#app-notes). The Mac 0.5.0 downloads predate these features.

## Run your own comparison

In **Benchmarks**, pick a suite, check the models you want and click **Run benchmark**. Your last run stays in your browser, separate from the published scores. You can also run all installed models from the terminal.

```bash
python -m opendive benchmark --suite workflows --out results.json
python -m opendive.report results.json > results.csv
```

For a longer test, run from source and open **Benchmarks → Projects → Cases → Marathons**. Both projects keep going after mistakes. Change **Seed** to give every model the same fresh data. The [guide to long tasks](benchmarks/endurance.md) covers screen runs and the command line too. The packaged Mac preview still includes the original suites.

To test one skill, choose **Benchmarks → Capabilities**, pick a model and click **Run 4 cases**. The [testing notes](benchmarks/capabilities.md) explain each check and how to repeat it.

## Help improve it

Have a task that trips up a model? [Open an issue](https://github.com/somsagar07/open-dive/issues/new) with the request, the model you tried and what you expected it to do. A link to a failed attempt is especially helpful. Please leave out personal data.

[MIT license](LICENSE) · Model weights have their own licenses.
