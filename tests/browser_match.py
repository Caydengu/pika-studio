"""Offline match controls must describe the frame currently under the playhead."""

import os

from playwright.sync_api import sync_playwright
import pytest

from studio.compare_edits import export
from test_compare_edits import releases as releases, pair as pair


@pytest.mark.parametrize("width,motion,reverse", [(320, "reduce", False), (1366, "no-preference", True)])
def test_unmatched_gap_and_fast_switches(pair, tmp_path, width, motion, reverse):
    a, b = pair
    path = export(a, b, tmp_path / "pair.html")
    first, second = (b, a) if reverse else (a, b)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("PIKA_CHROME"),
            args=[
                "--disable-gpu",
                "--disable-background-networking",
                "--disable-audio-output",
                "--alsa-output-device=null",
            ],
        )
        ui = browser.new_page(viewport={"width": width, "height": 820}, reduced_motion=motion)
        errors = []
        network = []
        ui.on("pageerror", lambda error: errors.append(str(error)))
        ui.on("request", lambda req: network.append(req.url) if req.url.startswith("http") else None)
        ui.context.set_offline(True)
        ui.set_default_timeout(10000)
        ui.goto(path.as_uri())

        def load(slot, movie):
            with ui.expect_file_chooser() as picker:
                ui.locator("#choose" if slot == "A" else "#B").click()
            picker.value.set_files(str(movie))
            ui.wait_for_function("s=>active===s && clip?.sha256 && clip.video.readyState>=1", arg=slot)

        def at(f):
            ui.locator("#seek").evaluate("(s,v)=>{s.value=v;s.dispatchEvent(new Event('input'))}", f)
            ui.wait_for_function("n=>!clip.video.seeking && frame===n", arg=f)

        load("A", first)
        load("B", second)
        slot, other = ("B", "A") if reverse else ("A", "B")
        ui.locator("#sourceFrame").click()
        if not reverse:
            ui.locator("#A").click()
        assert ui.evaluate("active") == slot
        at(23)
        shape = ui.locator("video").bounding_box()
        ui.locator("#" + other).click()
        assert ui.evaluate("[active,frame]") == [slot, 23]
        at(28)
        assert not ui.locator("#toast").is_visible()
        assert "sky" in ui.locator("#matchInfo").inner_text()
        assert ui.locator("video").bounding_box() == shape
        at(23)
        assert "Only in " + slot in ui.locator("#matchInfo").inner_text()
        assert ui.locator("#priorMatch").inner_text() == "← 4f"
        assert ui.locator("#laterMatch").inner_text() == "5f →"
        ui.locator("#priorMatch").click()
        assert ui.evaluate("frame") == 19
        assert not ui.locator("#priorMatch").is_visible()
        at(0)
        assert not ui.locator("#priorMatch").is_visible()
        ui.locator("#laterMatch").click()
        assert ui.evaluate("frame") == 2
        at(47)
        assert not ui.locator("#laterMatch").is_visible()
        ui.locator("#priorMatch").click()
        assert ui.evaluate("frame") == 45
        at(23)
        ui.locator("#elapsed").click()
        assert not ui.locator("#laterMatch").is_visible()
        ui.locator("#sourceFrame").click()
        ui.locator("#laterMatch").click()
        assert ui.evaluate("frame") == 28
        ui.locator("#text").fill("Sky on the longer timeline")
        ui.locator("#save").click()
        ui.locator("#" + other).click()
        assert ui.evaluate("[active,frame]") == [other, 0]
        ui.locator("#text").fill("The same sky after trimming")
        ui.locator("#save").click()
        ui.locator("#" + slot).click()
        ui.evaluate("document.activeElement.blur()")
        # Five rapid switches, then step the selected film.
        for _ in range(5):
            ui.keyboard.press("b")
            ui.wait_for_timeout(85)
        ui.wait_for_function("()=>!clip.video.seeking")
        ui.keyboard.press("ArrowRight")
        ui.wait_for_function("()=>!clip.video.seeking")
        assert ui.evaluate("[active,frame]") == [other, 1]
        assert "same sky after" in ui.locator("#notes").inner_text()
        assert "longer timeline" not in ui.locator("#notes").inner_text()
        assert ui.locator("#play").get_attribute("aria-label") == "Play"
        ui.locator("#play").hover()
        assert ui.locator("#play").get_attribute("aria-label") == "Play"
        ui.locator("#play").click()
        ui.wait_for_function("()=>!clip.video.paused && $('play').getAttribute('aria-label')==='Pause'")
        ui.locator("#play").click()
        ui.wait_for_function("()=>clip.video.paused && $('play').getAttribute('aria-label')==='Play'")
        assert ui.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert not errors and not network
        browser.close()
