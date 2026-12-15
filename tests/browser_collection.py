"""Optional offline media check. Requires Playwright and a Chrome build with H.264 support."""

from pathlib import Path
from time import monotonic
import os
import subprocess

from PIL import Image
from playwright.sync_api import sync_playwright, expect
import pytest

from studio import collection
from studio.project import executable


@pytest.fixture
def screen(tmp_path):
    # Redraw a second in a small local movie so the test needs no network or sample download.
    Image.new("RGB", (160, 90), "#421").save(tmp_path / "Sea.png")
    src = tmp_path / "Ship.mp4"
    subprocess.run(
        [
            executable("ffmpeg"),
            "-nostdin",
            "-v",
            "error",
            "-loop",
            "1",
            "-i",
            str(tmp_path / "Sea.png"),
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-t",
            "1",
            str(src),
        ],
        check=True,
    )
    (tmp_path / "North.mp4").write_bytes(src.read_bytes())
    (tmp_path / "notes.txt").write_text("Local notes")
    config = dict(
        title="The sea",
        kicker="Atlantic",
        intro="Look over the wing.",
        hero="Sea.png",
        repository="Example/Studio",
        tag="v1",
        films=[
            ["1 second", "Ship.mp4", "From the bow", 0, 50],
            ["Aerial", "North.mp4", "From the cockpit", 0.2, 25],
        ],
        stills=[["The sea", "Sea.png"]],
        links=[["Notes", "notes.txt"]],
        resources=[["Story", "README.md", "Plan"]],
        files=[
            ["Ship.mp4", "Movies"],
            ["North.mp4", "Movies"],
            ["Sea.png", "Stills"],
            ["notes.txt", "Text"],
        ],
    )
    index = tmp_path / "index.html"
    collection.export(config, tmp_path, index)
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.getenv("PIKA_CHROME"),
            headless=True,
            args=["--disable-gpu", "--disable-sync", "--disable-background-networking", "--mute-audio"],
        )
        ctx = b.new_context(offline=True, accept_downloads=True, viewport=dict(width=390, height=844))
        page = ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "request",
            lambda req: errors.append(req.url) if req.url.startswith(("http:", "https:")) else None,
        )
        page.goto(index.as_uri())
        yield page
        b.close()
    assert not errors


def test_playback_and_fallback(screen, tmp_path):
    page = screen
    page.locator("#open button").click()
    movie = page.locator("video")
    expect(movie).to_be_visible()
    until = monotonic() + 8
    while movie.evaluate("v=>v.currentTime") <= 0:
        assert monotonic() < until, "Local movie could not play"
        page.wait_for_timeout(40)
    page.keyboard.press("Escape")
    expect(movie).to_have_count(0)
    page.locator("#hero").click()
    expect(page.locator("#stage img")).to_be_visible()
    page.locator("#done").click()
    (tmp_path / "North.mp4").unlink()
    page.locator(".thumb").click()
    expect(page.locator("#warning")).to_contain_text("North.mp4")
    expect(page.locator("#get")).to_have_attribute(
        "href", "https://github.com/Example/Studio/releases/download/v1/North.mp4"
    )
    expect(page.locator("#original")).to_be_hidden()


def test_layout_download_and_filters(screen):
    page = screen
    for w in (320, 390, 765, 1240, 1920):
        page.set_viewport_size(dict(width=w, height=850))
        assert page.evaluate("document.documentElement.scrollWidth") <= w
    page.locator("#choose").select_option(label="Movies")
    expect(page.locator(".file")).to_have_count(2)
    page.locator("#find").fill("ship")
    expect(page.locator(".name a")).to_have_attribute("href", "./Ship.mp4")
    page.locator("#remote").click()
    expect(page.locator(".name a")).to_have_attribute(
        "href", "https://github.com/Example/Studio/releases/download/v1/Ship.mp4"
    )
    page.locator(".hash").click()
    expect(page.locator(".sums code")).to_have_text(page.evaluate("book.files[0].sha256"))
    with page.expect_download() as event:
        page.locator("#save").click()
    assert len(Path(event.value.path()).read_text().splitlines()) == 4
