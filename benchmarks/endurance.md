# How far can a model get before it makes a mistake?

[Projects](https://somsagar07.github.io/open-dive/#projects) · [Screen runs](https://somsagar07.github.io/open-dive/#screen-runs) · [Scores by model](endurance.csv) · [Actions and timings](endurance.json)

Qwen3-VL 8B passed 19 of 20 [Basics](https://somsagar07.github.io/open-dive/#sandbox/qwen3-vl-8b) and 31 of 60 [Workflows](https://somsagar07.github.io/open-dive/#workflows/qwen3-vl-8b). Its best start on a project was six requests in a row. In the [48-request project](https://somsagar07.github.io/open-dive/#projects/qwen3-vl-8b/50), it got 21 requests right across the whole run.

Take [one vendor decision](https://somsagar07.github.io/open-dive/#projects/qwen3-vl-8b/2/2). Arlo charged $23 and took six days. Vale charged $24 and could deliver in three. The order had to arrive within three days. The model chose Arlo and budgeted $115 for five units. Vale would have cost $120 and met the deadline.

## What counts

No model finished a whole project or screen queue in the first run. That makes pass rate alone a poor way to compare these models. The long-task tables rank by **correct requests or saved records**. We also show perfect runs and the longest stretch of correct work from the start of any one case.

| Test | Cases per model | What the model has to do |
|---|---:|---|
| Projects | 48 | Work through 4, 8, 12, 16, 20 or 24 requests in one workspace. Eight cases at each length. The first miss ends the case. |
| Project marathons | 2 | Handle all 32 or 48 requests, even after a mistake. Both count toward Projects. |
| Screen runs | 16 | Use one instruction to process 4, 6, 10 or 20 records. Four types of queue at each length. |

**Read the denominator carefully.** Each model has 752 scheduled requests. Qwen3-VL 8B reached 204 and got 109 right. The remaining 548 requests earned zero because their projects ended early. Compare the marathons for equal exposure. Every model saw all 80 requests, with 33 correct for Qwen3-VL 8B and 27 for Phi-4 Mini. The CSV includes correct, graded and possible checkpoints. A graded checkpoint is a request the model received or a record it saved.

### Projects

The sandbox starts with existing folders, notes and tasks that the model must preserve. A new request arrives with the actual current state. Each answer is a plan of up to ten commands. The model sees the result when the next request arrives. It gets no grade, solution or reset during the case.

Cases combine four-request sections on project setup, vendor selection, priority routing, scheduling, expense audits, cleanup, revisions and shift handoffs. The 48-request case also covers a ticket backlog, capacity, last-minute changes and a final review. The [task generator](../opendive/project_tasks.py) and [grader](../opendive/projects.py) are public.

We check additions, order, task status, calculator output, theme and the active app. Equivalent calculations with the same result count. Invalid plans make no edits. In a marathon, a valid plan that does the wrong thing changes the workspace. Each later request is graded on its own edits against the original brief. A mistake can make later requests harder. A correct later edit can still earn credit.

### Screen runs

Each [queue](../opendive/screen_runs.py) shows one form at a time. On each step the model gets a fresh 960 × 600 screenshot, the same instruction and its previous actions. Options shuffle between records.

- **Dispatch** asks for the depot and pickup time of a particular order in a manifest.
- **Support** routes tickets and decides urgency from VIP status and time remaining.
- **Claims** checks the category and compares the amount claimed with quantity × price + fee − credit.
- **Shifts** finds the day and time two named people have in common.

A record takes at least three clicks. Select two values and click Save. A wrong save advances the queue without credit. The longest queues require at least 60 clicks and allow 84 actions. The general limit is four actions per record plus four spare actions for the queue. Five consecutive actions without a state change, an invalid response or an early finish ends the run.

Of 80 attempts, 43 stalled, 33 returned an invalid response, two reached the step limit and two reached the end with errors. Qwen3-VL 4B got five of its 28 saved records right. Qwen3-VL 8B got two of 14 right. Each model had 160 records scheduled. [Watch a correct save followed by repeated clicks](https://somsagar07.github.io/open-dive/#screen-runs/qwen3-vl-8b/13).

## Repeat the test

From a [source checkout](../docs/setup.md), choose **Benchmarks → Projects** or **Screen runs**. The case picker lets you run the shortest cases, the longest ones, a single case or the whole suite. Choose a seed and keep it fixed across models. The public run uses seed 0. Other seeds vary the data within the same templates.

```bash
python -m opendive models
python -m opendive benchmark --suite extended --model Qwen/Qwen3-VL-8B-Instruct --out long.json
python -m opendive.report long.json > long.csv
python -m opendive benchmark --suite projects --seed 42 --model Qwen/Qwen3-1.7B --out fresh.json
```

`--suite screen-runs` requires a vision model. `--suite extended` runs both new suites where supported. `--suite all` includes the four original simulations. The default keeps the shorter run. [Writer](writer.md) uses a separate real desktop.

The published run used Linux, one RTX 4090, PyTorch 2.11.0, Transformers 5.5.0 and Pillow 12.0.0. We used the [same model revisions and decoding settings as the core suites](README.md#run-it-yourself). The 450 project attempts took 1,505 model calls. The 80 screen attempts took 463. Times measure model inference, so an early failure can look fast.

These are public simulations with repeated task patterns, one seed and one attempt per case. They measure this model and controller together. They can’t establish reliability on unfamiliar software. Use fresh seeds for development and report them separately.

## Verify the results

`python -m unittest tests.test_projects tests.test_screen_runs tests.test_endurance` checks that legal plans can complete every project and that simulated clicks can complete every queue through the visible controls. It also tests failure paths, cancellation and score reporting.

To rebuild the reference from complete seed-0 reports with the same model revisions, use `python -m benchmarks.endurance runs/*.json --out verified.json` with a new filename. The verifier rejects missing or duplicate attempts, inconsistent environments and mismatched grades. [Building the leaderboard](../leaderboard/README.md) replays the stored actions and regenerates the screenshots.
