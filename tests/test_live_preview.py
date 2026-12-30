"""Run with the web extra, Playwright and Chrome installed."""

import json
import os
import shutil
import subprocess
import sys

import pytest

playwright = pytest.importorskip("playwright.sync_api")
pytest.importorskip("rawpy")


@pytest.fixture
def editor_page():
    with playwright.sync_playwright() as runner:
        chrome = os.environ.get("CHROME_BIN") or shutil.which("google-chrome")
        browser = runner.chromium.launch(executable_path=chrome)
        server = subprocess.Popen(
            [sys.executable, "-m", "digikam_mcp.editor", "--port", "0", "--no-browser"],
            stdout=subprocess.PIPE, text=True,
        )
        try:
            url = server.stdout.readline().split()[-1]
            page = browser.new_page(viewport={"width": 1360, "height": 820})
            page.set_default_timeout(10000)
            page.goto(url)
            page.wait_for_selector(".thumb:nth-child(4) img")
            yield page
        finally:
            browser.close()
            server.terminate()
            server.wait(timeout=10)


def test_slider_paints_before_release(editor_page):
    page = editor_page
    previews = []
    def record(request):
        if request.url.endswith("/api/preview"):
            previews.append(request)
    page.on("request", record)

    def sample():
        return page.locator("#result").evaluate("""async canvas => {
            await new Promise(resolve => requestAnimationFrame(resolve))
            const ctx = canvas.getContext('2d')
            const pixel = ctx.getImageData(canvas.width/2, canvas.height/2, 1, 1).data
            return {width:canvas.width, rgb:Array.from(pixel), histogram:document.querySelector('#histogram').toDataURL()}
        }""")

    initial = sample()
    slider = page.locator("#exposure")
    box = slider.bounding_box()
    y = box["y"] + box["height"] / 2
    page.mouse.move(box["x"] + box["width"] * .5, y)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * .29, y)
    dark = sample()
    page.mouse.move(box["x"] + box["width"] * .69, y, steps=10)
    light = sample()
    assert sum(dark["rgb"][:3]) < sum(initial["rgb"][:3]) < sum(light["rgb"][:3])
    assert dark["histogram"] != light["histogram"]
    assert not previews
    final_value = float(slider.input_value())

    with page.expect_response("**/api/preview") as rendered:
        page.mouse.up()
    assert rendered.value.ok
    playwright.expect(page.locator("#result")).to_have_attribute("width", str(initial["width"]))
    assert len(previews) == 1
    options = json.loads(previews[0].headers["x-edit"])
    assert options["edits"]["basic"]["exposure"] == final_value
    page.click("#undo")
    assert sample()["rgb"] == initial["rgb"]
    assert float(slider.input_value()) == 0


def test_late_preview_cannot_replace_a_drag(editor_page):
    page = editor_page
    canvas = page.locator("#result")
    width = canvas.get_attribute("width")
    held = []
    page.route("**/api/preview", lambda route: held.append(route))
    slider = page.locator("#exposure")
    with page.expect_request("**/api/preview"):
        slider.press("ArrowLeft")
    box = slider.bounding_box()
    y = box["y"] + box["height"] / 2
    page.mouse.move(box["x"] + box["width"] / 2, y)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * .8, y, steps=4)
    playwright.expect(canvas).not_to_have_attribute("width", width)
    snapshot = canvas.evaluate("el => el.toDataURL()")

    with page.expect_response("**/api/preview") as stale:
        held[0].continue_()
    assert stale.value.ok
    stale.value.finished()
    canvas.evaluate("async el => { await new Promise(resolve => requestAnimationFrame(resolve)) }")
    assert canvas.evaluate("el => el.toDataURL()") == snapshot
    page.unroute("**/api/preview")
    with page.expect_response("**/api/preview") as latest:
        page.mouse.up()
    assert latest.value.ok
    playwright.expect(canvas).to_have_attribute("width", width)
