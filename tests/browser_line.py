"""Check the phone viewport, shuffled key and rapid switches on one video clock."""

from dataclasses import asdict
from io import BytesIO
import os
import subprocess
import time

from PIL import Image
from playwright.sync_api import sync_playwright
import pytest

from studio import line_test
from studio.project import Episode, digest, executable


@pytest.fixture
def page_file(tmp_path):
    media = tmp_path / "test.mp4"
    sources = ";".join(
        f"color=c={c}:s=90x160:r=24:d=5[{n}]" for n, c in enumerate(("red", "lime", "blue"))
    )
    subprocess.run(
        [
            executable("ffmpeg"),
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            sources + ";[0][1][2]hstack=inputs=3",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo:d=5",
            "-c:v",
            "libx264",
            "-g",
            "12",
            "-threads",
            "2",
            "-c:a",
            "aac",
            str(media),
        ],
        check=True,
    )
    span = line_test.graphics.spans(Episode("habakkuk@feature"))[0]
    records = [dict(frame=f, curve=line_test.curves(span, f, 6)) for f in range(span.start, span.end)]
    info = dict(
        episode="fixture",
        movie=digest(media),
        fps=24,
        frames=[514, 634],
        span=asdict(span),
        delay=6,
        measurement=records,
    )
    return line_test.save(tmp_path / "player.html", info, media)


@pytest.mark.parametrize("width,height", [(320, 670), (860, 440), (1280, 880)])
def test_blind_clock(page_file, width, height):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("PIKA_CHROME"),
            args=[
                "--disable-audio-output",
                "--disable-background-networking",
                "--disable-gpu",
                "--alsa-output-device=null",
            ],
        )
        page = browser.new_page(
            offline=True, viewport=dict(width=width, height=height), reduced_motion="reduce"
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
        page.goto(page_file.as_uri())

        def wait(condition):
            end = time.monotonic() + 6
            while time.monotonic() < end:
                if page.evaluate(condition):
                    return
                page.wait_for_timeout(30)
            raise AssertionError((condition, errors))

        wait('video.readyState>=2 && document.fonts.status==="loaded"')
        assert page.evaluate("document.body.scrollWidth<=innerWidth && video.paused && frame===514")
        assert page.locator("#play").bounding_box()["y"] + 44 <= height
        assert page.locator("#notes").is_hidden()
        page.locator("#key").click()
        order = page.evaluate("order")
        assert sorted(order) == [0, 1, 2]
        for f in [555, 586, 613, 563, 586, 555, 563]:
            page.locator("#track").evaluate("(s,f)=>{s.value=f;s.dispatchEvent(new Event('input'))}", f)
            wait(f"frame==={f} && !video.seeking")
            expected = {
                555: ["Off"] * 3,
                586: ["100%"] * 3,
                613: ["Off"] * 3,
                563: ["16.5%", "25.8%", "1.8%"],
            }[f]
            assert page.locator(".stats output").all_text_contents() == [expected[k] for k in order]
        for i, k in enumerate("abc"):
            page.keyboard.press(k)
            pixels = Image.open(BytesIO(page.locator(".screen").screenshot())).convert("RGB")
            for x in (0.04, 0.5, 0.96):
                colour = pixels.getpixel((round(pixels.width * x), pixels.height // 2))
                assert colour[order[i]] > 210 and sum(colour) < 300
            assert page.evaluate("frame") == 563
        page.locator("#mute").click()
        page.locator("#key").click()
        page.locator("#start").click()
        wait("frame===545 && !video.seeking")
        page.locator("#next").click()
        wait("frame===546 && !video.seeking")
        page.evaluate(
            "window.interruptions=[];for(let e of ['seeking','pause','loadstart'])video.addEventListener(e,()=>window.interruptions.push(e))"
        )
        page.locator("#play").click()
        wait("!video.paused && frame>548")
        page.evaluate("()=>{for(let n of [0,1,2,0,1,2,2,1])keys[n].click();}")
        wait("frame>=567")
        assert page.evaluate("[window.interruptions,active,video.muted,video.paused]") == [
            [],
            1,
            True,
            False,
        ]
        page.locator("#play").click()
        assert page.evaluate("video.paused")
        assert not errors
        browser.close()
