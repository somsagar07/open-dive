"""Exercise a local build or a deployed Pages site with headless Chrome."""

import argparse
import json
from pathlib import Path
from urllib.parse import urljoin
from xml.etree import ElementTree

from playwright.sync_api import sync_playwright
from opendive import benchmark

from .build import DATA, HERE, REPO, SUITES, URL, slug


def check_header(page):
    star = page.get_by_role("link", name="Star on GitHub")
    assert star.is_visible() and star.get_attribute("href") == REPO
    assert page.evaluate("""() => {
        const links = Array.from(document.querySelectorAll('header a'))
          .map(a => a.getBoundingClientRect()).filter(r => r.width);
        return links.every((a,i) => a.left >= 0 && a.right <= innerWidth &&
          links.slice(i+1).every(b => a.right <= b.left || b.right <= a.left ||
            a.bottom <= b.top || b.bottom <= a.top));
    }""")


def verify(url, capture):
    local = json.loads((DATA / "local.json").read_text(encoding="utf-8"))
    writer = json.loads((DATA / "osworld-writer.json").read_text(encoding="utf-8"))
    sizes = dict(
        local["suites"],
        writer=len({r["metric"] for r in writer["results"]}),
        **benchmark.EXTENDED,
    )
    models = len(local["models"])
    vision = sum(m["vision"] for m in local["models"])
    total = sum(
        n * (vision if k in benchmark.VISUAL | {"writer"} else models)
        for k, n in sizes.items()
    )
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1200, "height": 630})
        page.set_default_timeout(12000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "response",
            lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None,
        )
        assert page.goto(url).ok
        page.wait_for_selector("#workflows tbody tr")
        assert page.locator(".stats dd").all_inner_texts() == [
            str(models),
            str(sum(sizes.values())),
            f"{total:,}",
        ]
        metadata = json.loads(
            page.locator('script[type="application/ld+json"]').text_content()
        )
        assert metadata["@type"] == "Dataset"
        if capture:
            page.screenshot(path=str(HERE.parent / "docs/leaderboard.png"))
        for key in SUITES:
            page.locator(f'nav a[href="#{key}"]').click()
            rows = page.locator(f"#{key} tbody tr")
            assert rows.count() == (
                vision if key in benchmark.VISUAL | {"writer"} else models
            )
            assert rows.first.is_visible()
            percent = [
                float(r.get_attribute("data-value"))
                for r in page.locator(f"#{key} tbody .col-1").all()
            ]
            assert percent == sorted(percent, reverse=True)
            page.locator(f"#{key} th.col-3 button").click()
            timings = [
                float(r.get_attribute("data-value"))
                for r in page.locator(f"#{key} tbody .col-3").all()
            ]
            assert timings == sorted(timings)
            rows.first.click()
            page.wait_for_selector("#cases details")
            assert page.locator("#cases details").count() == sizes[key]
            page.keyboard.press("Escape")
        page.goto(url + "#projects")
        assert (
            page.locator("#projects .progress-grid:visible .progress-model").count()
            == models
        )
        assert (
            page.locator(
                "#projects .progress-grid:visible .progress-model a.cell"
            ).count()
            == models * 48
        )
        page.locator('#projects a[href="#projects/qwen3-vl-8b/50/21"]').click()
        page.wait_for_selector("#cases details[open] .focused-step")
        assert "Request 21" in page.locator("#cases .focused-step").inner_text()
        assert page.locator("#cases details[open] .checkpoint").count() == 48
        page.locator(".close").click()
        page.locator("#projects .progress-pick").select_option("48")
        assert (
            page.locator(
                "#projects .progress-grid:visible .progress-model a.cell"
            ).count()
            == models * 32
        )
        page.goto(url + "#screen-runs/qwen3-vl-8b/1")
        page.wait_for_selector("details[open] .screen img")
        assert page.locator("#cases details").count() == 16
        page.locator(".close").click()
        page.locator('#screen-runs a[href="#screen-runs/qwen3-vl-8b/13/1"]').click()
        page.get_by_alt_text("Simulated screen before step 3", exact=True).wait_for()
        opened = page.locator("#cases details[open] .result")
        assert "Process all 20 records" in opened.inner_text()
        assert "Saved correctly" in opened.inner_text()
        page.get_by_role("slider", name="Jump to step").press("Home")
        page.get_by_alt_text("Simulated screen before step 1", exact=True).wait_for()
        page.locator(".close").click()
        page.goto(url + "#projects/qwen3-vl-8b/2/2")
        page.wait_for_selector("#cases details[open] .focused-step")
        decision = page.locator("#cases .focused-step").inner_text()
        assert "Vale" in decision and "Arlo" in decision
        page.locator(".close").click()
        page.goto(url + "#interactive/qwen3-vl-8b/13")
        page.locator("details[open] .screen img").wait_for()
        page.wait_for_function(
            'document.querySelector(".screen img")?.naturalWidth === 960'
        )
        page.locator(".marker").first.wait_for()
        page.get_by_label("Next step").click()
        page.get_by_alt_text("Simulated screen before step 2").wait_for()
        page.locator("#status").select_option("pass")
        page.locator("#group").select_option("Book a meeting")
        page.get_by_label("Search tasks").fill("Tuesday")
        assert page.locator("#cases details").count() == 1
        page.locator("#cases details summary").click()
        page.wait_for_url("**/#interactive/qwen3-vl-8b/14")
        page.reload()
        page.wait_for_selector("details[open] .screen img")
        assert "Tuesday" in page.locator("#cases details[open] summary").inner_text()
        page.locator(".close").click()
        for width in (320, 390, 700, 710, 900, 1280):
            page.set_viewport_size({"width": width, "height": 844})
            check_header(page)
            assert page.locator('header a[href="demo/"]').is_visible()
            for key in sizes:
                page.locator(f'nav a[href="#{key}"]').click()
                assert page.evaluate("""() => document.documentElement.scrollWidth<=innerWidth &&
                [...document.querySelectorAll('.suite:not([hidden]) .panel')].every(p=>p.scrollWidth<=p.clientWidth+1)"""), (
                    width,
                    key,
                )
        for file in (
            "summary.csv",
            "local.json",
            "osworld-writer.json",
            "endurance.json",
            "endurance.csv",
        ):
            resp = page.request.get(urljoin(url, file))
            assert resp.ok and resp.body() == (DATA / file).read_bytes(), file
        page.locator("#downloads summary").click()
        with page.expect_download() as download:
            page.get_by_text("Simulation scores").click()
        assert (
            Path(download.value.path()).read_bytes()
            == (DATA / "summary.csv").read_bytes()
        )
        plain = browser.new_page(java_script_enabled=False)
        assert plain.goto(url).ok
        assert plain.locator("tbody tr:visible").count() == 3 * models + 4 * vision
        assert plain.locator(".profiles div a").count() == models
        sitemap = page.request.get(urljoin(url, "sitemap.xml"))
        assert sitemap.ok
        indexed = {
            e.text
            for e in ElementTree.fromstring(sitemap.body()).findall("./{*}url/{*}loc")
        }
        assert (
            len(indexed) == models + 5
            and URL + "play/" in indexed
            and URL in indexed
            and URL + "demo/" in indexed
            and URL + "capabilities/" in indexed
            and URL + "routines/" in indexed
        )
        demo_url = urljoin(url, "demo/")
        assert plain.goto(demo_url).ok
        assert (
            plain.locator('link[rel="canonical"]').get_attribute("href")
            == URL + "demo/"
        )
        for width in (320, 390, 768, 1024, 1280):
            plain.set_viewport_size({"width": width, "height": 844})
            check_header(plain)
            assert plain.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for file in ("kyoto.mp4", "preview.png", "poster.png"):
            resp = plain.request.get(urljoin(demo_url, file))
            assert resp.ok and resp.body() == (HERE / "demo" / file).read_bytes()
        assert page.goto(demo_url).ok
        assert (
            page.locator('meta[property="og:image"]').get_attribute("content")
            == URL + "demo/preview.png"
        )
        page.context.grant_permissions(["clipboard-read", "clipboard-write"])
        share = page.locator("#share-demo")
        if share.inner_text() == "Copy demo link":
            share.click()
            assert page.evaluate("navigator.clipboard.readText()") == URL + "demo/"
        video = page.locator("video")
        video.evaluate("v => v.play()")
        page.wait_for_function("document.querySelector('video').currentTime > 0")
        assert video.evaluate(
            "v => v.videoWidth === 1440 && Math.round(v.duration) === 11"
        )
        for task, day in [(13, "Monday"), (14, "Tuesday")]:
            page.locator(f'a[href="../#interactive/qwen3-vl-8b/{task}"]').click()
            assert day in page.locator("#cases details[open] summary").inner_text()
            page.goto(demo_url)
        routine_url = urljoin(url, "routines/")
        assert plain.goto(routine_url).ok
        check_header(plain)
        assert plain.locator(".routine-group").count() == 6
        assert plain.locator(".routine-group .result").count() == 216
        assert plain.locator(".routine-group .example").count() == 24
        assert plain.locator("#view-checks details").count() == 2
        for filename in ("routine-scores.json", "window-view.json"):
            file = page.request.get(urljoin(routine_url, filename))
            assert file.ok and file.body() == (DATA / filename).read_bytes()
        page.goto(routine_url)
        page.locator('#groups a[href="#review-queue"]').click()
        assert page.locator(".routine-group:visible").count() == 1
        assert page.locator("#review-queue h2").is_visible()
        page.locator("#review-queue .sample-select").select_option("3")
        assert "draft 2" in page.locator("#review-queue .example:visible").inner_text()
        page.locator("#review-queue .panel details summary").first.click()
        assert page.locator("#review-queue details[open] .result").count() == 4
        with page.expect_download() as routine:
            page.locator("#review-queue a[download]").click()
        exported = json.loads(Path(routine.value.path()).read_text())
        assert (
            exported
            == json.loads((DATA / "routine-scores.json").read_text())["starters"][-1][
                "routine"
            ]
        )
        for width in (320, 390, 1280):
            page.set_viewport_size({"width": width, "height": 850})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        capurl = urljoin(url, "capabilities/")
        assert plain.goto(capurl).ok
        assert plain.locator(".group-results").count() == 11
        assert plain.locator(".group-results article").count() == 268
        assert plain.locator("#clicks article").count() == 40
        assert plain.locator(".control-report article").count() == 39
        for filename in ("capabilities.json", "controls.json", "reaction.csv"):
            resp = page.request.get(urljoin(capurl, filename))
            assert resp.ok and resp.body() == (DATA / filename).read_bytes()
        page.goto(capurl)
        page.locator('#groups a[href="#two-windows"]').click()
        page.locator("#two-windows details summary").first.click()
        assert page.locator("#two-windows details[open] article").count() == 4
        page.locator('nav a[href="#clicks"]').click()
        assert page.locator("#clicks").is_visible()
        page.locator("#clicks details summary").first.click()
        assert page.locator("#clicks details[open] article").count() == 4
        for width in (320, 390, 1280):
            page.set_viewport_size({"width": width, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator('nav a[href="#controls"]').click()
        assert page.locator("#controls").is_visible()
        for width in (320, 390, 1280):
            page.set_viewport_size({"width": width, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.set_viewport_size({"width": 1280, "height": 844})
        for model in local["models"]:
            path = f"models/{slug(model['name'])}/"
            assert plain.goto(urljoin(url, path)).ok
            assert (
                plain.locator('link[rel="canonical"]').get_attribute("href")
                == URL + path
            )
            assert URL + path in indexed
            assert plain.locator(".suite-report").count() == (
                7 if model["vision"] else 3
            )
            assert plain.locator("#workflows h2").is_visible()
            assert (
                plain.locator(".stats dd").last.inner_text()
                == f"{model['peak_allocated_mib'] / 1024:.2f} GiB"
            )
            for width in (320, 390, 1220):
                plain.set_viewport_size({"width": width, "height": 844})
                assert plain.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
                    [...document.querySelectorAll('.panel')].every(p=>p.scrollWidth<=p.clientWidth+1)"""), (
                    path,
                    width,
                )
        page.goto(urljoin(url, "models/qwen3-vl-8b/"))
        page.locator(".suite-report li a").first.click()
        page.wait_for_selector("#cases details[open]")
        assert (
            page.locator("#profile-link").get_attribute("href") == "models/qwen3-vl-8b/"
        )
        from .play_verify import check_challenge

        page.set_viewport_size({"width": 1200, "height": 630})
        check_challenge(page, url, capture)
        assert not errors, errors
        browser.close()
        print(
            f"PASS {url} · Demo playback and replays, GitHub links, 7 suites, marathon and screen run replays, {models} model pages, sitemap, {total} attempts, 268 capability attempts, 40 native click trials, 39 control checks, 216 routine attempts, window checks, search, filters, sorting, replay, sharing, responsive layout, exported data and HTML without JavaScript"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", default="http://127.0.0.1:8898/")
    parser.add_argument(
        "--capture",
        action="store_true",
        help="Refresh the README and social preview from a local build.",
    )
    args = parser.parse_args()
    verify(args.url.rstrip("/") + "/", args.capture)
