"""Exercise both takes, empty positions, evidence and a listening pass over a local file."""

import os

from playwright.sync_api import sync_playwright

from studio import board, renderer
from test_provenance import ep as ep, plates


def test_read_partial_take_on_a_phone(ep, tmp_path):
    plates(ep, 50, 24)
    file = renderer.folder(ep, ep.shots[1], 50, 24) / "0001.png"
    file.unlink()
    path = tmp_path / "Board.html"
    board.run(ep, path, scale=50, samples=24, compare=(100, None), audio=True)
    errors = []
    with sync_playwright() as tool:
        browser = tool.chromium.launch(
            executable_path=os.getenv("PIKA_CHROME"),
            args=[
                "--disable-audio-output",
                "--disable-background-networking",
                "--disable-gpu",
                "--alsa-output-device=null",
            ],
        )
        ctx = browser.new_context(offline=True, viewport={"width": 320, "height": 740})
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "request",
            lambda r: errors.append(r.url[:80]) if r.url.startswith(("http:", "https:")) else None,
        )
        page.goto(path.as_uri())
        assert page.locator("article").count() == 2
        assert page.locator("#shot-1 .hole").inner_text() == "Missing"
        assert "5 of 6" in page.locator("#count").inner_text()
        page.locator("#gaps").click()
        assert page.locator("article").count() == 1
        page.locator("#take").select_option("1")
        assert page.locator("article").count() == 0 and "6 of 6" in page.locator("#count").inner_text()
        page.locator("#gaps").click()
        page.locator("#sources-1 summary").click()
        assert page.locator("#sources-1 a").get_attribute("href") == "https://example.org"
        page.locator("#take").select_option("0")
        assert page.locator("#sources-1 a").is_visible()
        page.locator("#shot-1 figure button").first.click()
        assert page.locator("dialog").is_visible() and "Camera 4" in page.locator("#frame").inner_text()
        page.keyboard.press("Escape")
        page.locator("#follow").click()
        page.locator("#scrub").evaluate("(s)=>{s.value='0.75';s.dispatchEvent(new Event('input'))}")
        assert page.locator("article.active").get_attribute("id") == "shot-1"
        page.locator("#shot-0 .playhere").click()
        page.locator("#play", has_text="Pause").wait_for(timeout=3000)
        page.locator("#play", has_text="Play").wait_for(timeout=5500)
        page.locator("#log-0 summary").click()
        for width in [320, 390, 768, 900, 1440]:
            page.set_viewport_size(dict(width=width, height=800))
            assert page.evaluate("document.documentElement.scrollWidth") <= width
        assert not errors
        browser.close()
    assert not file.exists()
