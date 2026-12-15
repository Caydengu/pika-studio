"""Opt in with Playwright and PIKA_CHROME for sample-level checks of the offline desk."""

import os
from types import SimpleNamespace

import numpy as np
from playwright.sync_api import sync_playwright
import pytest
import soundfile as sf

from studio import mixroom
from studio.project import ff


@pytest.fixture(scope="module")
def desk(tmp_path_factory):
    root = tmp_path_factory.mktemp("mixroom")
    movie, target = root / "guide.mp4", root / "desk.html"
    ff("-f", "lavfi", "-i", "testsrc2=s=108x192:r=24", "-frames:v", "50", "-c:v", "libx264", movie)
    ep = SimpleNamespace(total=50, sr=48000, mix_samples=100000)
    rng = np.random.default_rng(24)
    a = rng.uniform(-0.47, 0.47, (ep.mix_samples, 2))
    b = rng.uniform(-0.37, 0.37, (ep.mix_samples, 2))
    files = {}
    for name, data in [("dialogue", a), ("foley", b), ("master", a + b)]:
        wav = root / (name + ".wav")
        sf.write(wav, data, 48000, subtype="PCM_24" if name == "master" else "FLOAT")
        files[wav.name] = wav
    plan = dict(
        title="Listen",
        frames=50,
        rate=48000,
        fps=24,
        assets={},
        scenes=[[0, 50, "Whole film", "What changed?"], [7, 33, "The cut", "Listen for the cut."]],
    )
    with target.open("wb") as stream:
        mixroom.page(stream, plan, ep, files, movie)
    return target


@pytest.fixture(scope="module")
def device():
    with sync_playwright() as pw:
        b = pw.chromium.launch(
            executable_path=os.getenv("PIKA_CHROME"),
            headless=True,
            args=["--disable-gpu", "--disable-sync", "--disable-background-networking", "--mute-audio"],
        )
        yield b
        b.close()


@pytest.mark.parametrize("mode", ["master", "speech", "effects", "mono", "silent"])
def test_audio_clock_at_nonzero_seek_and_over_repeat_boundaries(device, desk, mode):
    ctx = device.new_context(offline=True, viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: errors.append(r.url) if r.url.startswith(("http:", "https:")) else None)
    page.add_init_script("""window.AudioContext = class extends OfflineAudioContext {
        constructor(){super(2,127000,48000)}
        async resume(){}
    }""")
    page.goto(desk.as_uri())
    page.locator("#choices button").last.click()
    page.locator("#repeat").click()
    if mode == "speech":
        page.get_by_label("Solo Voice").click()
    if mode == "effects":
        page.get_by_label("Mute Voice").click()
    if mode == "mono":
        page.locator("#mono").click()
    if mode == "silent":
        page.get_by_label("Solo Voice").click()
        page.get_by_label("Mute Voice").click()
    peak = page.evaluate(
        """async mode=>{
        await arm();
        start(first+1);
        const n0=Math.round(playing.time*48000);
        const stride=(stop-first)*2000;
        const ref=buffers.map(b=>[b.getChannelData(0),b.getChannelData(1)]);
        const out=await audio.startRendering();
        let peak=0;
        for(let c=0;c<2;c++){
          const y=out.getChannelData(c);
          for(let n=256;n<out.length-n0;n++){
            const t=(n+2000)%stride;
            if(t<260||t>=stride-260)continue;
            const j=first*2000+t;
            const expected={master:ref[2][c][j],mono:(ref[2][0][j]+ref[2][1][j])/2,
              silent:0,speech:ref[0][c][j],effects:ref[1][c][j]}[mode];
            peak=Math.max(peak,Math.abs(y[n+n0]-expected*data.trim));
          }
        }
        return peak;
    }""",
        mode,
    )
    assert peak < 4e-7 and not errors
    page.locator("#zoom").click()
    assert page.locator("#film").bounding_box()["width"] > 230
    page.locator("#hide").click()
    assert not page.locator("#film").is_visible()
    page.locator("#restore").click()
    assert page.locator("#route").inner_text() == "Master · Stereo"
    assert page.evaluate("document.documentElement.scrollWidth===innerWidth")
    ctx.close()
