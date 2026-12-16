"""Exercise the mobile encoder on a one-second picture and a separate stereo master."""

from dataclasses import replace
import os
import shutil

import numpy as np
import pytest
import soundfile as sf

from studio import share
from studio.project import Episode, digest, ff, read


@pytest.fixture
def edit(tmp_path):
    ep = Episode("habakkuk@breath", build_root=tmp_path)
    ep.total = 24
    ep.shots = [replace(ep.shots[0], end=24)]
    ep.path("audio").mkdir(parents=True)
    return ep, ep.path("Final.mp4"), ep.path("on phone", "Share.mp4")


def test_two_pass_viewing_copy_uses_house_audio(edit, monkeypatch):
    if not all(shutil.which(os.getenv(cmd.upper(), cmd)) for cmd in ("ffmpeg", "ffprobe")):
        pytest.skip("Requires FFmpeg and FFprobe")
    ep, movie, out = edit
    # The fixture has no embedded sound. A successful stereo decode requires the correct WAV.
    ff(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=1080x1920:r=24:d=1",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-threads",
        2,
        "-vf",
        "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
        movie,
    )
    wave = 0.17 * np.sin(2 * np.pi * 440 * np.arange(ep.mix_samples) / ep.sr)
    sf.write(ep.path("audio/master.wav"), np.column_stack([wave, wave]), ep.sr)
    checks = []

    def checked(episode, path):
        checks.append((episode, path))
        return digest(path)

    monkeypatch.setattr(share, "check_inputs", checked)
    monkeypatch.setattr(share, "Episode", lambda name: ep)
    share.main(["--episode", ep.name, str(movie), "--out", str(out)])
    assert checks == [(ep, movie)] * 2
    info = read(out.with_suffix(".checks.json"))
    assert (info["width"], info["height"], info["decoded_frames"]) == (540, 960, 24)
    assert info["sha256"] == digest(out) and info["channels"] == 2 and info["rate"] == 48000
    assert info["file"] == out.name and info["scope"] == "technical"
    assert set(out.parent.iterdir()) == {out, out.with_suffix(".checks.json")}


@pytest.mark.parametrize("suffix", [".mp4", ".checks.json", ".cut.json"])
def test_share_preserves_existing_files(edit, suffix):
    ep, movie, out = edit
    out.parent.mkdir()
    conflict = out.with_suffix(suffix)
    conflict.write_bytes(b"keep")
    with pytest.raises(ValueError, match="already exists"):
        share.make(ep, movie, out)
    assert conflict.read_bytes() == b"keep" and list(out.parent.iterdir()) == [conflict]


@pytest.mark.parametrize("change", ["picture", "mix"])
def test_share_discards_changed_source(edit, monkeypatch, change):
    ep, movie, out = edit
    movie.write_bytes(b"picture")
    ep.path("audio/master.wav").write_bytes(b"sound")

    def changed(source, mix, stage):
        stage.write_bytes(b"encoded")
        (source if change == "picture" else mix).write_bytes(b"changed")

    monkeypatch.setattr(share, "_encode", changed)
    monkeypatch.setattr(share, "check_inputs", lambda episode, path: digest(path))
    monkeypatch.setattr(share, "verify", lambda *args, **kwargs: {})
    with pytest.raises(ValueError, match="changed"):
        share.make(ep, movie, out)
    assert not list(out.parent.iterdir())
