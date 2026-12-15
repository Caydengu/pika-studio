"""Optional offline Chrome check. Run explicitly with pytest and Playwright installed."""

import os

import cv2
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright, expect
import pytest

from studio import cover, print_export
from studio.project import digest, read, write


@pytest.fixture(scope="module")
def chrome():
    with sync_playwright() as driver:
        executable = os.getenv("PIKA_CHROME")
        browser = driver.chromium.launch(
            executable_path=executable,
            headless=True,
            args=["--disable-gpu", "--disable-sync", "--disable-background-networking"],
        )
        yield browser
        browser.close()


@pytest.fixture
def screen(chrome):
    ctx = chrome.new_context(offline=True, accept_downloads=True)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def offline(req):
        if req.url.startswith(("http:", "https:")):
            errors.append(req.url)

    page.on("request", offline)
    yield page
    ctx.close()
    assert not errors


def flat(tmp_path, number):
    raw = tmp_path / f"raw{number}.png"
    assert cv2.imwrite(str(raw), np.full((960, 540, 3), number, np.uint16))
    img = tmp_path / f"art{number}.png"
    meta = print_export.export(raw, img)
    write(
        img.with_suffix(".json"), dict(schema="pika-print-v1", view=dict(size=meta["size"]), print=meta)
    )
    return img


def test_local_export_warning_and_crop(screen, tmp_path):
    desk = tmp_path / "desk.html"
    light = flat(tmp_path, 65535)
    page = screen
    cover.export(desk, still=light)
    page.goto(desk.as_uri())
    expect(page.locator("#pick")).to_be_enabled()
    expect(page.locator("#feedback")).to_contain_text("Light behind")
    dark = flat(tmp_path, 4351)
    page.locator("#file").set_input_files(dark)
    expect(page.locator("#identity")).to_contain_text("Local picture")
    expect(page.locator("#feedback")).to_have_text("")
    expect(page.locator("#crop-info")).to_contain_text("fits")
    for w, h in [(1340, 850), (768, 1024), (390, 844), (320, 661)]:
        page.set_viewport_size(dict(width=w, height=h))
        assert page.evaluate("document.documentElement.scrollWidth") <= w
    page.locator("#enlarge").click()
    expect(page.locator("#large")).to_be_visible()
    page.locator("#back").click()
    page.locator("#top").focus()
    page.keyboard.press("End")
    expect(page.locator("#crop-info")).to_contain_text("crosses")
    page.locator("#sans").click()
    page.locator("#cue").fill("W" * 32)
    expect(page.locator("#feedback")).to_contain_text("Shorten")
    expect(page.locator("#jpeg")).to_be_disabled()
    page.locator("#reset").click()
    page.locator("#json").set_input_files(dark.with_suffix(".json"))
    expect(page.locator("#issue")).to_be_visible()
    page.locator("#reset").click()
    expect(page.locator("#issue")).to_be_hidden()
    for name, ext in [("design", "json"), ("jpeg", "jpg")]:
        with page.expect_download() as download:
            page.locator("#" + name).click()
        download.value.save_as(tmp_path / ("saved." + ext))
    assert read(tmp_path / "saved.json") == read(cover.DEFAULT)
    with Image.open(tmp_path / "saved.jpg") as img:
        assert img.format == "JPEG" and img.size == (540, 960)
    page.locator("#line1").fill("A different plan")
    page.locator("#json").set_input_files(tmp_path / "saved.json")
    expect(page.locator("#line1")).to_have_value(read(cover.DEFAULT)["headline"][0])


def test_changed_embedded_print_fails_closed(screen, tmp_path):
    desk = tmp_path / "changed.html"
    art = flat(tmp_path, 12288)
    cover.export(desk, still=art)
    desk.write_text(desk.read_text(encoding="utf-8").replace(digest(art), "f" * 64), encoding="utf-8")
    screen.goto(desk.as_uri())
    expect(screen.locator("#issue")).to_contain_text("print has changed")
    expect(screen.locator("#jpeg")).to_be_disabled()
