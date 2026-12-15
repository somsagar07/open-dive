# OSWorld Writer pilot

Five installed vision models attempted the same four tasks in LibreOffice Writer. The reference run took 88 model calls and 27 desktop inputs. **2 of 20 saved documents passed.** Each original document scored zero before editing. The model reported completion three times. Only one of those documents passed its grader.

| Model | Page numbers | Font | Heading | Page break | Passed |
|---|---|---|---|---|---|
| Qwen3-VL 8B | Fail | Fail | Fail | Pass | 1/4 |
| Qwen3-VL 4B | Fail | Fail | Fail | Fail | 0/4 |
| Qwen3-VL 2B | Fail | Fail | Fail | Fail | 0/4 |
| SmolVLM2 500M | Fail | Fail | Fail | Fail | 0/4 |
| LLaVA OneVision 7B | Fail | Fail | Pass | Fail | 1/4 |

[Saved reference results](osworld-writer.json) · [Runner](../opendive/osworld.py) · [Pinned files and hashes](../opendive/writer-sha256.json)

## How to interpret the scores

This adapted pilot uses four public [OSWorld task specifications](https://github.com/xlang-ai/OSWorld/tree/824274da89357f35f0be3d2dcb5c1f568c0ebf80/evaluation_examples/examples/libreoffice_writer), their original DOCX files and their [upstream grading functions](https://github.com/xlang-ai/OSWorld/blob/824274da89357f35f0be3d2dcb5c1f568c0ebf80/desktop_env/evaluators/metrics/docs.py). Each task opens one document and can be graded from that document alone. The runner skips an unused OCR import. Files are fetched on first use, checked against SHA-256 hashes and cached in `.runs/osworld`. The project does not redistribute the documents.

This is a small development set. Earlier pilot runs on these same tasks informed the controller instructions, repeated-action checks and verification logic. The table reports one complete run with the resulting controller. These results should not be compared with an official OSWorld leaderboard. The [OSWorld V2 task files](https://huggingface.co/datasets/xlangai/osworld_v2_tasks) require separate access and were excluded.

The test machine used an RTX 4090, Linux, LibreOffice 24.2.7.2 and a disposable 1280 × 800 Xvfb display. Each trial starts a fresh Writer process with a temporary profile, a private working directory and an isolated network namespace. It uses bubblewrap on a merged-usr Linux distribution. There is no desktop shell or OSWorld VM. The model sees screenshots and its task. It cannot call a document-editing API or inspect the grader through the action interface.

The runner allows eight inputs and two correction attempts. It rechecks the screenshot after each input. If Writer retains focus the harness sends Ctrl+S, then applies the upstream metric to the DOCX on disk. A focus change can end the trial before saving. The metric for page breaks counts breaks in the document. It does not establish whether the new page is in the intended location. Other graders also test specific properties and can miss unrelated changes.

In the JSON, `outcome` records the controller's stopping reason, `before` and `score` are document grades, `steps` counts model actions, and `inference_ms` sums model inference time, excluding model loading, application startup, interaction delays and grading. The dashboard displays each stopping reason alongside its grade.

## Run it

Use a Linux machine with Xvfb, bubblewrap, LibreOffice Writer, Python 3 and user namespaces enabled. Install the optional Python dependencies in the Open Dive environment. The first run needs access to GitHub and Hugging Face. Select **Benchmarks → Writer** in the dashboard or run the command below from the project root.

```bash
.venv/bin/python -m pip install -r requirements-osworld.txt
.venv/bin/python -m opendive.osworld \
  --model Qwen/Qwen3-VL-8B-Instruct \
  --model Qwen/Qwen3-VL-4B-Instruct \
  --model Qwen/Qwen3-VL-2B-Instruct \
  --model HuggingFaceTB/SmolVLM2-500M-Video-Instruct \
  --model llava-hf/llava-onevision-qwen2-7b-ov-hf \
  --output .runs/writer.json
```

Use one `--model` per installed vision model. Set `--xvfb` if the binary is outside the virtual environment and PATH. The browser runs four tasks per model in a separate process. Stop takes effect between models. The browser keeps the last run separately from the supplied reference report.
