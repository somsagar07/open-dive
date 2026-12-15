# How Open Dive benchmarks desktop agents

[Open the leaderboard](https://somsagar07.github.io/open-dive/) · [Core scores](summary.csv) · [Long tasks](endurance.md) · [Writer pilot](writer.md)

The public leaderboard covers **202 tasks and 1,530 attempts**. We kept the [980 original simulation attempts](local.json) and [20 Writer attempts](writer.md) intact. [Projects and Screen runs](endurance.md) add 530 attempts with the same model revisions. Each model gets one scored attempt at each task it can run. Scores stay separate because a single click, a long project and a real document measure different things.

For specific questions such as whether a model can read a change or carry a number into a second window, see the [capability results](https://somsagar07.github.io/open-dive/capabilities/). The [testing notes](capabilities.md) cover 268 additional development attempts, 40 timed click trials and 39 checks of the app itself. They don’t affect these seven rankings.

You can [turn a demonstration into your own benchmark](../docs/routines.md). The [routine gallery](https://somsagar07.github.io/open-dive/routines/) has 216 attempts on six templates with four input examples each, plus the [desktop image checks](window-view.json). It has separate scores.

| Suite | Tasks | Models | What earns a pass |
|---|---:|---:|---|
| [Basics](https://somsagar07.github.io/open-dive/#sandbox) | 20 | 9 | Leave the entire simulated workspace in the requested state. |
| [Workflows](https://somsagar07.github.io/open-dive/#workflows) | 60 | 9 | Complete the plan and preserve unrelated data on every turn. |
| [Targeting](https://somsagar07.github.io/open-dive/#vision) | 24 | 5 | Click inside the correct target on the first try. |
| [Interactive](https://somsagar07.github.io/open-dive/#interactive) | 28 | 5 | Finish the task in a simulated app within six actions. |
| [Writer](https://somsagar07.github.io/open-dive/#writer) | 4 | 5 | Save a document that passes the upstream check in LibreOffice. |
| [Projects](https://somsagar07.github.io/open-dive/#projects) | 50 | 9 | Make the right edits on every request, up to 48 in one workspace. |
| [Screen runs](https://somsagar07.github.io/open-dive/#screen-runs) | 16 | 5 | Process a queue of 4 to 20 changing forms from one instruction. |

## Three results worth a closer look

- **A correct calculation can lead to a wrong note.** Qwen3-VL 8B led Workflows with 31 of 60. In [workflow 20](https://somsagar07.github.io/open-dive/#workflows/qwen3-vl-8b/20) it submitted `3*18+4*12` to Calculator, then wrote `114` in Notes. The result was `102`. A plan is generated all at once, so the model can’t see the calculator output until the next request.
- **The interface matters.** Phi-4 Mini led the text-only models with 21 of 60 workflows. Qwen3-VL 4B returned 57 invalid responses on that suite. In [one example](https://somsagar07.github.io/open-dive/#workflows/qwen3-vl-4b/20), it added a paragraph after the JSON. Open Dive rejects extra prose for every model. Changing the prompt or using constrained decoding could change the ranking.
- **One accurate click only gets you so far.** Qwen3-VL 2B hit 14 of 24 targets. On [the changing screens](https://somsagar07.github.io/open-dive/#interactive/qwen3-vl-2b) it completed 0 of 28 tasks. The 8B model handled [all four report exports](https://somsagar07.github.io/open-dive/#interactive/qwen3-vl-8b/17), yet struggled to enter a name in a project form.

## What the models see

[Basics](../opendive/benchmark.py) and [Workflows](../opendive/workflows.py) give the model a request and the current workspace state. Six cases each cover planning, state tracking, transferring data, filtering, formatting and decisions. Another twelve cover arithmetic. The remaining twelve are three-turn conversations. The next request is revealed only if the previous turn passed. Every field is graded after each turn. Equivalent calculations are accepted if the result matches.

[Targeting](../opendive/targeting.py) uses 960 × 600 screenshots of toolbars, project lists, calendars and charts. [Interactive](../opendive/interactive.py) covers project forms, file selection, preferences, meetings, report exports, an inbox and supply orders. The model gets a fresh screen after each action. An incorrect submission ends the task. Open an attempt to step through the reconstructed screens. A red circle marks the predicted click.

The [Writer pilot](writer.md) has a different controller, documents, step limit and grader. A model can claim it finished and still fail the document check. This small adapted subset doesn’t give an official OSWorld score.

The original simulation report contains 1,416 scored model calls. We corrected the grammar in three supply orders with singular quantities and reran those three prompts on all five vision models. Only the final wording and its results appear here.

The [long runs](endurance.md) keep the model’s actual workspace after a mistake in either marathon. The screen queues show a fresh image after each action and shuffle the options between forms. Open the [CSV](endurance.csv) for counts or the [raw report](endurance.json) for the requests, responses, timings and grades.

## How to read the numbers

- **Success rate** is the fraction of tasks passed in that suite. Projects and Screen runs rank by correct requests and records. Unreached work earns zero credit. The default order breaks ties by median time.
- **Median and P95** use total inference time per attempt, including failures. Each timed call includes input processing and decoding. Loading a model, drawing a screen and grading are excluded. P95 uses the nearest rank. An early failure can be fast, so the CSV also includes the median time among successful attempts.
- **Peak GPU** is the largest PyTorch allocation while loading and running each model across its simulated suites. Drivers and the caching allocator can use more memory. The Writer pilot has no memory measurement.

These measurements come from one Linux machine with an NVIDIA GeForce RTX 4090. A single run on a small set of layouts can’t predict reliability on your desktop. The visual fixtures use DejaVu Sans when available. Other fonts can change the model’s answer.

## Run it yourself

Follow the [Transformers setup](../docs/setup.md#transformers). The recorded environment used PyTorch 2.11.0, Transformers 5.5.0 and Pillow 12.0.0. The runner loads one checkpoint at a time, issues a short unscored warm-up and uses greedy decoding with BF16 on the reference GPU. A structured turn allows ten actions and 192 output tokens. A visual step allows 100 output tokens.

```bash
hf download Qwen/Qwen3-VL-8B-Instruct --revision 0c351dd01ed87e9c1b53cbc748cba10e6187ff3b
python -m opendive benchmark --suite interactive --model Qwen/Qwen3-VL-8B-Instruct --out results.json
python -m opendive.report results.json > results.csv
python -m unittest discover -s tests -v
```

For all installed models, `python -m opendive benchmark --out results.json` runs the four original simulated suites. Choose `--suite extended` for the two new suites or `--suite all` for all six simulations. [Writer runs separately](writer.md). The [raw report](local.json) lists each checkpoint revision. When editing this benchmark, run the tests and [build the public leaderboard](../leaderboard/README.md) to replay responses, check each task has a legal solution and verify the CSV.
