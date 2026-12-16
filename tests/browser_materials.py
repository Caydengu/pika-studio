"""Use two pure colours to check the dividing line and control state on small screens."""

from io import BytesIO
import os

from PIL import Image
from playwright.sync_api import sync_playwright
import pytest

from studio import material_sheet as sheet
from test_material_sheet import setup_pair, NOTES


@pytest.mark.parametrize("width,height", [(320, 670), (390, 844), (860, 440), (1350, 860)])
def test_shade_split(tmp_path, width, height):
    f, log = setup_pair(tmp_path)
    rec, shots = sheet.assemble(f, tmp_path, log, NOTES)
    page = sheet.save(tmp_path / "sea.html", NOTES, rec, shots)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("PIKA_CHROME"),
            args=["--disable-background-networking", "--disable-sync", "--disable-gpu"],
        )
        ctx = browser.new_context(offline=True, viewport=dict(width=width, height=height))
        p = ctx.new_page()
        events = []
        p.on("pageerror", lambda e: events.append(str(e)))
        p.on("request", lambda r: events.append(r.url) if r.url.startswith("http") else None)
        p.goto(page.as_uri())
        p.evaluate("document.fonts.ready")
        assert p.evaluate("document.documentElement.scrollWidth") <= width
        assert p.locator("#plain").evaluate("img=>img.naturalWidth") == 320

        def ends():
            frame = Image.open(BytesIO(p.locator("#plate").screenshot())).convert("RGB")
            return [frame.getpixel((round(frame.width * f), 30)) for f in (0.15, 0.85)]

        red = (255, 0, 0)
        blue = (0, 0, 255)
        assert ends() == [red, blue]
        p.locator('[data-value="0"]').click()
        assert ends() == [blue, blue]
        p.keyboard.press("c")
        assert ends() == [red, red]
        p.locator("#zoom").click()
        assert p.locator("#zoom").get_attribute("aria-pressed") == "true"
        p.locator('[data-value="50"]').click()
        assert ends() == [red, blue]
        r = p.locator("#split")
        r.press("ArrowRight")
        assert r.input_value() == "51"
        r.click(position=dict(x=0.72 * r.bounding_box()["width"], y=30))
        assert 70 <= int(r.input_value()) <= 74
        p.locator("#next").click()
        assert r.input_value() == "50"
        assert p.evaluate("document.documentElement.scrollWidth") <= width
        assert not events
        browser.close()
