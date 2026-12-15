"""Exercise recording, editable templates, replay and local grading in Chrome."""

import json
from pathlib import Path
import threading

from opendive import server


def check_routines(browser, url, output):
    page = browser.new_page(viewport={"width": 1280, "height": 850})
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_default_timeout(6000)
    page.goto(url + "#routines")
    page.wait_for_selector("#suggestions button", state="attached")
    assert page.locator("#routines .routine-tile").count() == 6, (
        "Starter library unavailable"
    )
    page.screenshot(path=str(output / "routines.png"), full_page=True)
    page.locator("#settings").click()
    page.locator('[data-pref="view"]').select_option("trim")
    page.locator('[data-pref="left"]').fill("20")
    page.locator("[data-dismiss]").first.click()
    page.reload()
    page.locator("#settings").click()
    assert page.locator('[data-pref="left"]').input_value() == "20"
    page.locator("[data-dismiss]").first.click()
    page.locator("#teach-start").click()
    page.locator('[data-app="Files"]').click()
    page.locator("#manual input").fill("Orchid")
    page.locator("#manual button").click()
    page.locator("#window .items", has_text="Orchid").wait_for()
    page.locator('[data-app="Notes"]').click()
    page.locator("#app-title", has_text="Notes").wait_for()
    page.locator("#undo").click()
    page.locator("#teach").click()
    page.locator("#routine-name").wait_for()
    assert page.locator(".routine-step").count() == 2
    page.locator("#routine-name").fill("Filing")
    page.locator("#routine-request").fill("Create a folder called Orchid")
    page.locator("[data-parameter]").last.click()
    page.locator("#input-name").fill("client")
    page.locator("#add-input").click()
    assert (
        page.locator("#routine-request").input_value()
        == "Create a folder called {{client}}"
    )
    page.locator("#routine-save").click()
    field = page.locator('[data-field="client"]')
    field.fill("Bayside")
    page.locator("#routine-preview").click()
    page.locator("#routine-apply").wait_for()
    assert "Bayside" in page.locator("#routine-plan").inner_text()
    assert "Bayside" not in page.locator("#window").inner_text()
    with page.expect_download() as transfer:
        page.locator("#routine-export").click()
    shared = json.loads(Path(transfer.value.path()).read_text())
    assert shared["steps"] == [["open", "Files"], ["folder", "{{client}}"]]
    assert "Orchid" not in str(shared) and "Bayside" not in str(shared)
    page.reload()
    page.locator(".routine-tile", has_text="Filing").click()
    assert field.input_value() == ""
    field.fill("Riverside")
    page.locator("#routine-preview").click()
    page.locator("#routine-apply").click()
    page.locator("#window .items", has_text="Riverside").wait_for()
    page.locator("#undo").click()
    assert page.locator("#window").is_hidden(), "Routine undo left a partial edit"
    page.locator('nav a[href="#routines"]').click()
    page.locator(".routine-tile", has_text="Filing").click()
    field.fill("Riverside")
    page.locator("#routine-preview").click()
    page.locator("#routine-compare").click()
    page.locator('#routine-models input[value="rules"]').check()
    qwen = page.locator('#routine-models input[value="Qwen/Qwen3-1.7B"]')
    if qwen.count():
        qwen.check()
    page.locator("#routine-run").click()
    page.locator("#routine-results .trial", has_text="Quick commands").wait_for(
        timeout=90000
    )
    page.locator("#routine-results .trial", has_text="Pass").first.wait_for(
        timeout=90000
    )
    page.locator("#routine-report").wait_for(timeout=90000)
    with page.expect_download() as saved:
        page.locator("#routine-report").click()
    report = json.loads(Path(saved.value.path()).read_text())
    assert any(r["model"] == "rules" and r["passed"] for r in report["results"])
    assert len(report["results"]) == 1 + int(qwen.count() > 0)
    page.screenshot(path=str(output / "routine-run.png"), full_page=True)
    page.locator("[data-through='1']").click()
    page.locator("#routine-apply").click()
    page.locator("#window:visible").wait_for()
    assert "Riverside" not in page.locator("#window").inner_text()
    page.locator('nav a[href="#routines"]').click()
    page.locator("#routine-file").set_input_files(
        {
            "name": "wrong.json",
            "mimeType": "application/json",
            "buffer": json.dumps(dict(shared, steps=[["click", "2"]])).encode(),
        }
    )
    page.locator("#routine-error:not(:empty)").wait_for()
    page.locator("#routine-file").set_input_files(
        {
            "name": "good.json",
            "mimeType": "application/json",
            "buffer": json.dumps(shared).encode(),
        }
    )
    page.locator("#routine-save").wait_for()
    assert page.locator("#routine-name").input_value() == "Filing"
    page.locator("#routine-back").click()
    page.locator(".routine-tile", has_text="Project kickoff").click()
    page.locator("#routine-preview").click()
    page.locator("#routine-apply").wait_for()
    page.screenshot(path=str(output / "routine-preview.png"), full_page=True)
    for width in (320, 390, 768, 1024):
        page.set_viewport_size({"width": width, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width
    field = page.locator('[data-field="project"]')
    field.fill("new")
    assert not page.locator("#routine-apply").is_visible(), (
        "Stale preview available after editing"
    )
    page.locator("#routine-edit").click()
    page.locator("#routine-save").wait_for()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.locator("#routine-back").click()
    page.locator(".routine-tile", has_text="Filing").click()
    page.locator("#routine-delete").click()
    page.locator("#delete-confirm").click()
    page.reload()
    page.locator("#teach-start").wait_for()
    assert page.locator(".routine-tile", has_text="Filing").count() == 0
    assert not errors, errors
    print(
        "PASS routine capture, input replacement, private export, import validation, preview, undo, grading, mobile layout and deletion",
        flush=True,
    )
    page.close()


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright

    http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    output = Path(".runs/studio")
    output.mkdir(exist_ok=True, parents=True)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome")
            check_routines(browser, f"http://127.0.0.1:{http.server_port}/", output)
            browser.close()
    finally:
        http.shutdown()
        http.server_close()
