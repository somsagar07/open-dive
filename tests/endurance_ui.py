"""Browser checks for the long suites, including partial runs and export."""

import json
from pathlib import Path


def inspect_projects(page):
    page.locator('[data-suite="projects"]').click()
    page.locator("#extent").select_option("marathon")
    if page.locator(".choices input").count():
        assert page.locator("#run-count").inner_text().endswith("2 cases")
    page.locator("#extent").select_option("49")
    if page.locator(".choices input").count():
        assert page.locator("#run-count").inner_text().endswith("1 case")
    page.locator("#seed").fill("41")
    page.locator("#seed").blur()
    for width in (320, 390, 820, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.locator('[data-detail="Qwen/Qwen3-VL-8B-Instruct"]').click()
    assert "33/80" in page.locator(".case-summary .breakdown").inner_text()
    page.locator(".case").last.locator("summary").click()
    assert page.locator(".case").last.locator(".checkpoint").count() == 48
    assert "Request 48" in page.locator(".case").last.inner_text()
    page.locator("[data-dismiss]").click()


def inspect_screens(page):
    page.locator('[data-suite="screen-runs"]').click()
    assert page.locator(".choices input[value='Qwen/Qwen3-1.7B']").count() == 0
    page.locator('[data-detail="Qwen/Qwen3-VL-8B-Instruct"]').click()
    page.get_by_alt_text("Simulated screen before step 1").wait_for()
    assert page.locator(".case").count() == 16
    replay = page.locator('.case[data-case="4"]')
    replay.locator("summary").click()
    slider = replay.get_by_role("slider", name="Replay step")
    last = slider.get_attribute("max")
    assert int(last) >= 18
    slider.press("End")
    replay.get_by_alt_text(f"Simulated screen before step {last}").wait_for()
    slider.press("Home")
    replay.get_by_alt_text("Simulated screen before step 1", exact=True).wait_for()
    page.locator("[data-dismiss]").click()


def local_project(page):
    page.locator('[data-suite="projects"]').click()
    page.locator("#extent").select_option("0")
    page.locator("#seed").fill("12")
    page.locator("#run").click()
    page.locator(".result-title h2", has_text="Last run").wait_for(timeout=90000)
    with page.expect_download() as dl:
        page.locator("#export").click()
    data = json.loads(Path(dl.value.path()).read_text())
    assert len(data["results"]) == 1 and data["seed"] == 12
    assert data["suites"] == {"projects": 50} and data["partial"]
    assert data["results"][0]["total"] == 4 and data["results"][0]["checks"]
    page.reload()
    page.locator('[data-suite="projects"]').click()
    page.locator(".result-title h2", has_text="Last run").wait_for()
    page.locator("#view").select_option("reference")
    page.locator(".result-title h2", has_text="Reference run").wait_for()
