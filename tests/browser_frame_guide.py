"""Run with Playwright and PIKA_CHROME. The director's lookup works offline."""

import os

from playwright.sync_api import sync_playwright

from studio.frame_guide import export
from studio.project import Episode


def test_cross_edition_frame_guide(tmp_path):
    page = export(
        Episode("habakkuk"), ["habakkuk@feature", "habakkuk@short"], "Habakkuk", tmp_path / "clock.html"
    )
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            executable_path=os.getenv("PIKA_CHROME"),
            args=["--disable-gpu", "--disable-background-networking"],
        )
        ui = b.new_page(viewport=dict(width=320, height=800))
        ui.context.set_offline(True)
        errors = []
        ui.on("pageerror", lambda e: errors.append(str(e)))
        ui.goto(page.as_uri())

        def set_frame(key, n):
            node = ui.locator("#" + key)
            node.fill(str(n))
            node.press("Enter")

        def expect(*vals):
            assert [ui.locator("#" + k).input_value() for k in ["shot", "film", "edit", "take"]] == list(
                map(str, vals)
            )

        set_frame("film", 668)
        expect("match", 668, 669, 1)
        ui.locator("#matches button").last.click()
        expect("match", 553, 554, 1)
        set_frame("edit", 98)
        expect("convoy", 97, 98, 2)
        set_frame("take", 1)
        assert ui.locator("#alert").inner_text()
        ui.locator("#take").press("Escape")
        expect("convoy", 97, 98, 2)
        set_frame("take", 52)
        ui.locator("#matches button").last.click()
        expect("convoy", 206, 207, 52)
        ui.locator("#next").click()
        expect("gap", 207, 208, 78)
        ui.locator("#shot").select_option("afterspan")
        expect("afterspan", 628, 629, 115)
        assert ui.locator("#matches button").count() == 0
        assert ui.evaluate("document.documentElement.scrollWidth") <= 320
        assert not errors
        b.close()
