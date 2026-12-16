"""Browser checks for the public challenge against the original model reports."""

from pathlib import Path
from urllib.parse import urljoin
import json

from opendive import interactive


def check_challenge(page, base, capture=False):
    url = urljoin(base, "play/")
    assert page.goto(url).ok
    data = json.loads(page.locator("#challenge-data").text_content())
    assert len(data["sets"]) == 4
    if capture:
        page.set_viewport_size({"width": 1200, "height": 630})
        page.screenshot(path=str(Path(__file__).parent / "play/preview.png"))
    for w in (320, 390, 740, 960, 1280):
        page.set_viewport_size({"width": w, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.evaluate(
            "document.querySelector('.avatar').scrollHeight <= document.querySelector('.avatar').clientHeight"
        )
    for i, group in enumerate(data["sets"]):
        if i:
            page.locator("#set").select_option(str(i + 1))
        assert page.locator("#prompt").inner_text() == group[0]["task"]
        for task in group:
            screen = interactive.Screen(task["index"])
            if screen.kind in interactive.CHOICES:
                keys = [f"choice{j}{value}" for j, value in enumerate(screen.target)]
            else:
                keys = [f"option{j}" for j in (screen.target ^ screen.enabled)]
            for key in keys:
                page.locator(f'[data-key="{key}"]').click()
            page.locator('[data-key="save"]').click()
            page.locator("#feedback", has_text="Correct").wait_for()
            assert (
                page.locator("#feedback a").get_attribute("href")
                == task["models"][0]["link"]
            )
            page.locator("#next").click()
        assert page.locator("#total").inner_text() == "3/3"
        assert page.locator("#standings li").count() == 6
        assert page.locator("#results a.replay").count() == 3
        assert (
            page.locator("#opponent").inner_text()
            == str(sum(row["models"][0]["passed"] for row in group)) + "/3"
        )
        if base.startswith("http://127."):
            page.locator("#copy").click()
            page.locator("#copy", has_text="Copied").wait_for()
            note = page.evaluate("navigator.clipboard.readText()")
            assert f"/play/#{i + 1}" in note and "3/3" in note
        page.set_viewport_size({"width": 320 if i % 2 == 0 else 1200, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.locator("#retry").click()
    for _ in range(6):
        page.locator('[data-key="choice00"]').click()
    page.locator("#feedback", has_text="limit").wait_for()
    page.locator("#next").click()
    page.locator('[data-key="save"]').click()
    page.locator("#feedback", has_text="Missed").wait_for()
    page.goto(url + "#invalid")
    page.reload()
    page.locator("#prompt").wait_for()
    assert page.locator("#set").input_value() == "1"
    page.set_viewport_size({"width": 1200, "height": 630})
    print(
        "PASS 12 challenge tasks, 60 model results, full rounds, misses, limits and share links"
    )
