# Public leaderboard

The [browser challenge](https://somsagar07.github.io/open-dive/play/) reuses 12 Interactive tasks and 60 recorded results. Four sets each cover a meeting, a report and preferences. The build clicks each control in the benchmark simulator to generate the possible transitions, checks the recorded model outcomes, then writes a static page. A human gets larger responsive controls. Models received screenshots. Every choice and submission uses one of the six actions allowed per task.

Share a set using `play/#1` through `play/#4`. The copy button includes the score after a completed set. The URL contains only the set number. The site never submits human scores to a server or includes them in the model rankings. Run `python -m unittest leaderboard.test_play` to check the generator. The browser verifier tests all four sets and refreshes the challenge preview when run locally with `--capture`.

[View the leaderboard](https://somsagar07.github.io/open-dive/) or build a local copy from the repository root. Use Python 3.11 or newer with DejaVu Sans available to Pillow for the same screen layout as the recorded run.

```bash
python -m pip install Pillow==12.0.0
python -m leaderboard.build
python -m http.server 8898 --bind 127.0.0.1 --directory dist/leaderboard
```

Open [localhost on port 8898](http://127.0.0.1:8898/). The build checks for missing models, tasks and duplicate attempts. It writes all seven score tables to HTML, then creates separate JSON files for each model and suite. The page downloads the selected details on demand. The visual replays use the same screen renderer as the local app.

The build replays the [long tasks](../benchmarks/endurance.md) and checks each score against the recorded actions. A link such as [project 2, request 2](https://somsagar07.github.io/open-dive/#projects/qwen3-vl-8b/2/2) opens a specific decision. For Screen runs the last number selects a saved record.

The [Pages workflow](../.github/workflows/pages.yml) publishes only `dist/leaderboard`. It includes the overview, one HTML page per model, the sitemap, the public benchmark reports, the sharing image and regenerated simulation frames. The [capabilities page](https://somsagar07.github.io/open-dive/capabilities/) includes the [additional model cases and control checks](../benchmarks/capabilities.md) in the HTML so the results work without JavaScript. It has no connection to the desktop controller or a local model server.

To check the page, install Playwright with `python -m pip install playwright` and use a local Chrome installation. With the preview server running, execute `python -m leaderboard.verify`. When publishing new results or design changes, use `python -m leaderboard.verify --capture` to refresh `docs/leaderboard.png`, then rebuild. This screenshot is used by the README and when sharing the site.

To check a deployment, run `python -m leaderboard.verify https://somsagar07.github.io/open-dive/`. The checks compare the downloaded files with the committed reports, exercise the visual replay and test the tables at several screen sizes with and without JavaScript.

The [routine gallery](https://somsagar07.github.io/open-dive/routines/) uses the bundled starter templates. The build replays parsed action plans against those examples, checks each final state and writes individual JSON downloads. Personal routines stay in the browser. See the [scoring guide](../docs/routines.md#compare-local-models).

The [11-second demo](https://somsagar07.github.io/open-dive/demo/) shows one recorded sandbox run on an RTX 4090. The video and README animation use the same session with Qwen3 1.7B already loaded. The two calendar links open individual Qwen3-VL 8B attempts. Neither the recording nor the replays run a model in the visitor’s browser.

The Pages workflow can publish a verification file for [IndexNow](https://www.indexnow.org/documentation) under the project’s own path. It uses the optional repository secret `OPENDIVE_INDEXNOW_KEY` for that purpose only. The workflow doesn’t send any URLs or visitor data to search engines. A local build or fork works without the key.
