"""Keep clean picture checks independent of editorial labels and render history."""

import os
import shutil
from types import SimpleNamespace

import numpy as np
import pytest

from studio import caption_delivery as delivery, caption_parity, dialogue, holds, provenance, titles
from studio.project import Episode, digest, ff, fingerprint, read, write


def test_first_film_final_clock(tmp_path):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    assert (ep.total, ep.fps, ep.mix_samples) == (1440, 24, 2880000)
    words = read(dialogue.lock(ep).with_suffix(".words.json"))
    cues = titles.load(ep)
    assert len(cues) == 34
    checks = holds.assess(ep, read(ep.home / "edit/holds.json"), words, cues)
    assert [r["frame"] for r in checks] == [121, 546, 700, 980, 1440]
    assert checks[2]["caption_answer"] == 700
    assert checks[2]["hold_frames"] / ep.fps == pytest.approx(0.60, abs=0.01)
    assert checks[-1]["hold_frames"] / ep.fps == pytest.approx(0.98, abs=0.01)
    dive = ep.select("wreck")[0].start
    assert next(c.end for c in cues if "ice melted" in c.text) == dive == 1309
    assert next(c.start for c in cues if c.text == "Decades later,") == dive + 5
    earlier = Episode("habakkuk@feature", build_root=tmp_path)

    def times(e):
        return [(s.id, e.local(s, n)) for s in e.shots for n in range(s.start, s.end)]

    old = times(earlier)
    shared = set(old)
    assert [t for t in times(ep) if t in shared] == old


@pytest.fixture
def receipt(tmp_path, monkeypatch):
    ep = SimpleNamespace(total=1, shots=[SimpleNamespace(samples=32)])
    movie = tmp_path / "test.mp4"
    movie.write_bytes(b"original")
    current = dict(mode="captions-only", scale=200, samples_override=None, crf=14, graphics=False)
    monkeypatch.setattr(provenance, "audio_input", lambda ep: {})
    monkeypatch.setattr(provenance, "cut_inputs", lambda *args: current)
    h = "a" * 64
    data = dict(
        schema=provenance.SCHEMA,
        inputs=current.copy(),
        movie_sha256=digest(movie),
        projections_sha256=None,
        png_sha256=[h],
        source_frames=[[h, None, "approved"]],
    )

    def save():
        write(movie.with_suffix(".cut.json"), dict(**data, receipt_sha256=fingerprint(data)))

    save()
    return ep, movie, data, save


def test_receipt_binds_movie_and_edit(receipt):
    ep, movie, data, save = receipt
    assert delivery.check_inputs(ep, movie) == digest(movie)
    movie.write_bytes(b"other")
    with pytest.raises(ValueError, match="Movie bytes"):
        delivery.check_inputs(ep, movie)


@pytest.mark.parametrize("change", ["labels", "projection", "samples", "edit", "source", "hash"])
def test_rejects_other_picture_even_with_updated_digest(receipt, change):
    ep, movie, data, save = receipt
    if change == "labels":
        data["inputs"]["mode"] = "captioned"
    elif change == "projection":
        data["projections_sha256"] = "b" * 64
    elif change == "samples":
        data["inputs"]["samples_override"] = 1
    elif change == "edit":
        data["inputs"]["graphics"] = True
    elif change == "source":
        data["source_frames"][0][2] = "pending"
    else:
        data["png_sha256"][0] = "b" * 64
    save()
    with pytest.raises(ValueError):
        delivery.check_inputs(ep, movie)


@pytest.mark.skipif(not shutil.which(os.environ.get("FFMPEG", "ffmpeg")), reason="Requires FFmpeg")
def test_water_colour_uses_encoded_luma(tmp_path):
    movie = tmp_path / "water.mp4"
    rgb = np.full((32, 64, 3), [12, 105, 150], np.uint8)
    ff(
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "64x32",
        "-i",
        "pipe:0",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-colorspace",
        "bt709",
        "-color_range",
        "tv",
        "-c:v",
        "libx264",
        "-crf",
        "0",
        movie,
        input=rgb.tobytes(),
    )
    with caption_parity._decoder(movie, 64, 0, 32, video_luma=True) as decode:
        assert decode(0).mean() == pytest.approx(rgb[0, 0] @ [0.2126, 0.7152, 0.0722], abs=1)
