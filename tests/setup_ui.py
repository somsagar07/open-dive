"""Exercise readiness, an isolated dry run, and app-specific instructions in Chrome."""

from pathlib import Path


def check_local_setup(browser, url, output):
    page = browser.new_page(viewport={"width": 1220, "height": 900})
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    try:
        page.goto(url + "/#models")
        page.locator("#check-select").select_option("rules")
        page.locator("#check-start").click()
        page.locator("#check-result", has_text="Pack camera").wait_for()
        assert page.locator("#check-result li").count() == 3
        assert "Passed" in page.locator("#check-result").inner_text()
        page.locator("#check-summary").click()
        assert page.locator("#readiness li").count() >= 5
        page.screenshot(path=str(Path(output) / "dry-run.png"))
        for width in [320, 390, 800, 1280]:
            page.set_viewport_size({"width": width, "height": 850})
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.locator("#settings").click()
        page.locator("#app-select").select_option("sandbox:Notes")
        page.locator("#app-note").fill("Keep notes concise.")
        page.locator("#app-select").select_option("sandbox:Tasks")
        assert page.locator("#app-note").input_value() == ""
        page.reload()
        page.locator("#check-select").wait_for()
        page.locator("#settings").click()
        page.locator("#app-select").select_option("sandbox:Notes")
        assert page.locator("#app-note").input_value() == "Keep notes concise."
        page.locator("#remove-note").click()
        assert page.locator("#app-note").input_value() == ""
        assert (
            page.evaluate(
                "Object.keys(JSON.parse(localStorage['dive-assistance']).appNotes).length"
            )
            == 0
        )
        assert not errors, errors
    finally:
        page.close()
    print("PASS setup checks, isolated preview and scoped app notes")
