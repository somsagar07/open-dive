"""Exercise the Mac setup browser flow with simulated OS grants and model downloads."""
from opendive import sandbox


def check_setup(browser, url, output):
    page = browser.new_page(viewport={"width": 1280, "height": 870})
    page.set_default_timeout(9000)
    errors, requests = [], []
    permission = {"screen": False, "input": False, "accessibility": False}
    catalog = [dict(id="rules", name="Quick commands", vision=False, provider="Built-in")]
    installed = dict(id="ollama/qwen3-vl:4b", name="qwen3-vl:4b", vision=True, provider="Ollama")
    status = dict(state="idle")

    def config(route):
        route.fulfill(json=dict(native=True, packaged=True, macOS=True, state=sandbox.empty(),
                                speech=True, models=catalog))

    def access(route):
        name = route.request.post_data_json.get("permission")
        if name:
            requests.append(name)
            permission[name] = True
        route.fulfill(json=dict(permissions=permission, ollama=True, download=status))

    def download(route):
        if "model" in route.request.post_data_json:
            assert route.request.post_data_json["model"] == "qwen3-vl:4b"
            status.update(state="running", model="qwen3-vl:4b", completed=1, total=2)
        else:
            status.update(state="complete")
            catalog.insert(0, installed)
        route.fulfill(json=status)

    page.on("pageerror", lambda err: errors.append(str(err)))
    page.route("**/api/config", config)
    page.route("**/api/mac", access)
    page.route("**/api/mac/model", download)
    try:
        page.goto(url + "/#mac-setup")
        page.locator("#mac-model").wait_for()
        page.screenshot(path=str(output / "mac-setup.png"))
        assert not requests
        page.locator("#mac-model").select_option("qwen3-vl:4b")
        page.locator("#mac-pull").click()
        page.locator("#mac-progress", has_text="50%").wait_for()
        page.locator("#mac-body", has_text="1 available").wait_for()
        for name in permission:
            page.locator(f'[data-grant="{name}"]').click()
        assert requests == list(permission)
        page.locator("#mac-refresh").click()
        page.locator(".mac-banner", has_text="Desktop ready").wait_for()
        page.locator(".mac-foot [data-dismiss]").click()
        page.locator("#mode").click()
        page.locator("#hostMode").click()
        page.locator("#controlMode").wait_for()
        assert "qwen3-vl:4b" in page.locator("#model").inner_text()
        page.locator("#settings").click()
        page.locator("#mac-setup").click()
        page.locator(".mac-banner", has_text="Desktop ready").wait_for()
        assert not errors, errors
        print("PASS Mac setup UI, model download progress and permission refresh (simulated)", flush=True)
    finally:
        page.close()
