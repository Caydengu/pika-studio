from dataclasses import replace
import json

import pytest
from PIL import Image

from studio.align import spoken
from studio.dialogue import lock
from studio.events import marks
from studio.project import Episode, read
from studio.renderer import folder, png_ok, sequence
from studio.titles import export, load, plate, timestamp


def episode(tmp_path, variant=None):
    return Episode("habakkuk", variant, tmp_path)


def test_clock_and_audio_marks(tmp_path):
    ep = episode(tmp_path)
    assert (ep.fps, ep.total, ep.seconds, ep.mix_samples) == (24, 1368, 57.0, 2736000)
    assert marks(ep)["ice_break"] == dict(frame=445, shot="ice", local=38, time=18.541667, sample=890000)
    assert marks(ep)["roof"]["sample"] == 1474000
    assert marks(ep)["dive"]["local"] == 1
    assert timestamp(ep.total, ep.fps) == "00:00:57,000"


def test_competing_hooks_leave_rest_fixed(tmp_path):
    a = episode(tmp_path)
    b = episode(tmp_path, "wide")
    assert len(a.shots) == len(b.shots) == 15
    assert a.shots[:2] != b.shots[:2] and a.shots[2:] == b.shots[2:]
    assert a.shots[1].end == b.shots[1].end == 121
    assert a.lines == b.lines


@pytest.mark.parametrize(
    "change", ["gap", "overlap", "late", "empty", "bad_source", "bad_claim", "path", "duplicate"]
)
def test_bad_editorial_inputs_are_rejected(tmp_path, change):
    ep = episode(tmp_path)
    if change == "gap":
        ep.shots[0] = replace(ep.shots[0], end=ep.shots[0].end - 1)
    if change == "overlap":
        ep.shots[1] = replace(ep.shots[1], start=3)
    if change == "late":
        ep.shots[-1] = replace(ep.shots[-1], end=ep.total + 1)
    if change == "empty":
        ep.shots[0] = replace(ep.shots[0], end=0)
    if change == "bad_source":
        ep.sources["references"]["perutz"].pop("locator")
    if change == "bad_claim":
        ep.lines[-1]["claims"] = ["fabricated"]
    if change == "path":
        ep.shots[-1] = replace(ep.shots[-1], inputs=["../../.env"])
    if change == "duplicate":
        ep.shots[1] = replace(ep.shots[1], id=ep.shots[0].id)
    with pytest.raises(ValueError):
        ep.validate()


def test_frame_selection_and_cache(tmp_path):
    ep = episode(tmp_path)
    ice = ep.select("ice")[0]
    assert ice.frames("bookends") == [1, 29, 58]
    with pytest.raises(ValueError):
        ice.frames("0,1")
    assert folder(ep, ice, 50, 24) != folder(ep, ice, 100, 24)
    assert folder(ep, ice, 50, 20) != folder(ep, ice, 50, 24)
    with pytest.raises(ValueError):
        sequence(ep, 50, 24, [ice])
    path = tmp_path / "f.png"
    Image.new("RGB", (90, 160), "white").save(path)
    assert png_ok(path, (90, 160)) and not png_ok(path, (88, 160))
    path.write_bytes(path.read_bytes()[:-6])
    assert not png_ok(path, (90, 160))


def test_actual_caption_glyphs(tmp_path):
    ep = episode(tmp_path)
    cues = load(ep)
    assert len(cues) > 12
    for cue in cues:
        y, scale, rgb = plate(cue.text, 540, 960)
        assert 0 <= y < 960 - len(rgb)
        assert scale.min() <= 0 and rgb.max() > 240
    srt = export(ep).read_text()
    assert "pykrete" in srt and "Habakkuk" in srt
    with pytest.raises(ValueError):
        plate("This is far too long for any one line on a phone", 1080, 1920)


def test_dry_speech_conform(tmp_path):
    ep = episode(tmp_path)
    f = lock(ep)
    import soundfile as sf

    meta = sf.info(str(f))
    assert meta.frames == ep.mix_samples and meta.channels == 1 and meta.samplerate == ep.sr
    words = read(f.with_suffix(".words.json"))
    assert abs(next(w["start"] for w in words if w["word"] == "cracks.") - 445 / 24) < 0.11
    assert len(words) == len(json.loads((ep.home / "voice/take.json").read_text())["text"].split())
    assert spoken("1942,") == "NINETEEN FORTY TWO"
    assert spoken("2,000") == "TWO THOUSAND"
    assert spoken("pykrete.") == "PIE CRETE"
