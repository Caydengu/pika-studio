"""End-to-end offline mobile picture, speech and context screening."""

import os
from pathlib import Path
import json
import subprocess

from playwright.sync_api import sync_playwright
import pytest

from studio import context_test as test
from studio.project import executable, read


def sample(path, colour, seconds, sound):
    argv = [
        executable("ffmpeg"),
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-f",
        "lavfi",
        "-i",
        f"color=c={colour}:s=180x320:r=24:d={seconds}",
    ]
    if sound:
        argv += [
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=211:r=48000:d={seconds}",
            "-c:a",
            "aac",
            "-ac",
            "2",
            "-movie_timescale",
            "48000",
        ]
    argv += ["-c:v", "libx264", "-threads", "2", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(argv, check=True)
    return path


@pytest.fixture(scope="module")
def page_file(tmp_path_factory):
    root = tmp_path_factory.mktemp("context")
    pairs = [
        (
            key,
            sample(root / (key + "s.mp4"), c, 0.5, False),
            sample(root / (key + "v.mp4"), c, 0.5, True),
        )
        for key, c in (("Q7", "blue"), ("M6", "red"))
    ]
    out = root / "read.html"
    test.build(pairs, sample(root / "scene.mp4", "yellow", 1, True), out)
    return out


def test_context_and_comparison(page_file):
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
            offline=True, viewport=dict(width=390, height=844), accept_downloads=True
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
        page.set_default_timeout(7500)
        page.goto(page_file.as_uri() + "#2")
        for i in range(3):
            assert page.locator("#comparison").is_hidden() and page.locator("#form").is_hidden()
            page.locator("#slate").click()
            page.locator("#next").wait_for()
            assert page.evaluate("document.body.scrollWidth<=innerWidth")
            page.locator("#answer").fill("Comment <i> " + str(i))
            page.locator("#next").click()
        page.locator("#feedback summary").click()
        assert not page.locator("#answers i").count()
        assert "Comment <i> 2" in page.locator("#answers").inner_text()
        with page.expect_download() as ticket:
            page.locator("#export").click()
        row = json.loads(Path(ticket.value.path()).read_text())
        assert row["version"] == "M6" and row["study"] == read(page_file.with_suffix(".json"))["study"]
        assert [s["frames"] for s in row["notes"]] == [12, 12, 24]
        assert all(s["plays_to_end"] == 1 and s["starts"] == 1 for s in row["notes"])
        page.reload()
        page.locator("#direct").click()
        assert page.locator("#export").is_hidden() and page.locator("#feedback").is_hidden()
        page.locator("#choices button").first.click()
        assert "Q7" in page.locator("#step").inner_text()
        page.locator("#passes button").last.click()
        assert page.locator("#choices").is_hidden()
        page.locator("#slate").click()
        assert not errors
        browser.close()
