# Open Dive benchmark results

See the separate [real LibreOffice Writer evaluation](writer.md) for the desktop controller.

**Nine models attempted 450 cases across 58 distinct tasks.** All nine ran 40 structured tasks. Five vision models also ran 18 visual tasks. The test harness made 634 scored model calls. Each row below is one model using Open Dive's existing prompts and strict JSON action interface.

[CSV summary](summary.csv) · [Recorded actions, timings and model revisions](local.json) · [Benchmark code](../opendive/benchmark.py)

## Choosing a model

- **Qwen3-VL 8B** completed 19 of 30 workflows and 5 of 12 interactive tasks, the highest scores on those suites. It used 16.59 GiB of peak PyTorch allocation on this run. Its success on all six follow-up cases did not extend to the six arithmetic workflows.
- **Phi-4 Mini** completed 15 workflows at 7.22 GiB of peak allocation. It led the four text-only models on the longer tasks.
- **Qwen3-VL 2B** reached all six isolated targets at a median of 215 ms, compared with 496 ms for the 8B model. Its 0/12 on interactive tasks shows how much harder it was to act on a changing screen.

## Task completion

| Model | Basics /10 | Workflows /30 | Targeting /6 | Interactive /12 | Peak GiB |
|---|---:|---:|---:|---:|---:|
| Qwen3-VL 8B | 10 | 19 | 6 | 5 | 16.59 |
| Phi-4 Mini | 9 | 15 | — | — | 7.22 |
| Qwen3-VL 2B | 9 | 10 | 6 | 0 | 4.14 |
| LLaVA OneVision 7B | 10 | 10 | 0 | 0 | 15.97 |
| Qwen3 1.7B | 10 | 8 | — | — | 4.07 |
| Qwen3 0.6B | 7 | 3 | — | — | 1.55 |
| SmolLM2 1.7B | 5 | 1 | — | — | 3.30 |
| Qwen3-VL 4B | 5 | 0 | 4 | 3 | 8.50 |
| SmolVLM2 500M | 2 | 0 | 0 | 0 | 1.28 |

A dash indicates an ineligible text-only model. Peak allocation is the maximum GPU memory occupied by PyTorch tensors while loading and running that model across its suites. Drivers and the caching allocator may require additional memory.

## Where longer plans failed

Each column covers six [workflows](../opendive/workflows.py). The first four groups use one request apiece. Follow-up cases use three requests, with each new request revealed after the previous turn passes.

| Model | Planning | State tracking | Transfer | Arithmetic | Follow-up |
|---|---:|---:|---:|---:|---:|
| Qwen3-VL 8B | 5 | 5 | 3 | 0 | 6 |
| Phi-4 Mini | 4 | 4 | 3 | 1 | 3 |
| Qwen3-VL 2B | 3 | 3 | 1 | 1 | 2 |
| LLaVA OneVision 7B | 5 | 3 | 0 | 0 | 2 |
| Qwen3 1.7B | 5 | 3 | 0 | 0 | 0 |
| Qwen3 0.6B | 2 | 1 | 0 | 0 | 0 |
| SmolLM2 1.7B | 0 | 1 | 0 | 0 | 0 |
| Qwen3-VL 4B | 0 | 0 | 0 | 0 | 0 |
| SmolVLM2 500M | 0 | 0 | 0 | 0 | 0 |

The planner generates the entire action list for a request before executing it. It cannot observe a calculation and reuse the computed result until the next turn. In workflow 20, Qwen3-VL 8B submitted the correct expression `3*18+4*12`, then wrote `114` in the note. The expected value was `102`. Other arithmetic cases failed because a model used an unsupported action or left the wrong app open.

Output formatting also affects the scores. The 4B model returned an invalid response on all 30 workflows. In 28 of them the recorded output included a `Note:` explanation after the proposed action list. Open Dive rejects extra prose for every model. A different prompting or constrained decoding setup could change these results.

## Acting on a changing screen

Each column covers four [interactive tasks](../opendive/interactive.py). Every attempt starts with a fresh simulated app. Only the current screenshot, task and previous actions reach the model. Its next action changes the app state, then the evaluator generates a fresh screenshot. There are at most six actions. A wrong final submission ends the attempt.

| Model | Project forms | File selection | Preferences |
|---|---:|---:|---:|
| Qwen3-VL 8B | 0 | 4 | 1 |
| Qwen3-VL 4B | 0 | 3 | 0 |
| Qwen3-VL 2B | 0 | 0 | 0 |
| LLaVA OneVision 7B | 0 | 0 | 0 |
| SmolVLM2 500M | 0 | 0 | 0 |

The project form requires a click or Tab to focus its field. Three attempts by the 8B model saved an empty name. On the other form it produced invalid JSON. The model did better with file selection, which required switching tabs, choosing a specific record and then pinning or archiving it.

Open **Benchmarks → Interactive**, choose a model row and expand a task. Use the step arrows to replay the simulated screens. A red ring marks the predicted click. No desktop input is sent.

## Reproduction and scoring

The reference machine used Linux, an NVIDIA GeForce RTX 4090, PyTorch 2.11.0, Transformers 5.5.0, Pillow 12.0.0 and DejaVu Sans. The report records the exact Hugging Face revision for each model. The CLI loads one checkpoint at a time in BF16 on this GPU, issues a short unscored warm-up and uses greedy decoding. Structured requests have a 192-token output cap and a limit of ten actions. Visual calls allow up to 100 output tokens.

- **Basics and workflows** use the same structured sandbox as the app. Scoring compares every field of the resulting state at each turn, preserving chronological order and unrelated content. Equivalent arithmetic expressions are accepted when the result matches. The first incorrect turn ends the task.
- **Targeting** scores one normalized click against the rectangular bounds of a named button on each of six 960 × 600 screenshots. **Interactive** checks the submitted outcome instead. Simulated screens use a fallback font when DejaVu Sans is unavailable, which may change predictions.
- **Timing** sums all inference calls up to success or failure for a case, including tokenization, image processing and decoding. The reported median and nearest-rank P95 exclude model loading, screen rendering and human review. Early failures can look fast. The CSV also reports the median among successes only.
- **Limitations** include one attempt per eligible model and task, few layouts, small sample sizes, and the same interface across different model families. These measurements describe Open Dive’s synthetic tasks. They do not establish reliability for a real desktop or provide OSWorld scores.

After [installing Open Dive](../README.md#install-on-another-machine), use the commands below from the repository root. The example downloads one model. To match the recorded checkpoint, supply `--revision` followed by its hash from `local.json`. Each additional model requires a separate download.

```bash
hf download Qwen/Qwen3-VL-8B-Instruct --revision 0c351dd01ed87e9c1b53cbc748cba10e6187ff3b
python -m opendive benchmark --suite interactive --model Qwen/Qwen3-VL-8B-Instruct --out results.json
python -m opendive.report results.json > results.csv
python -m unittest discover -s tests -v
```

The tests replay the recorded responses through the scorers and check the published CSV against the raw report. They also construct passing actions for every new task without invoking a model. To run all applicable suites on all installed models, use `python -m opendive benchmark --out results.json`.
