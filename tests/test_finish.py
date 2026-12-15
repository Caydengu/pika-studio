"""Exercise a two-second clock through the encoder and the independent decoder."""

from dataclasses import replace
from pathlib import Path
import shutil
import os

import numpy as np
import pytest
from PIL import Image
import soundfile as sf

from studio.finish import cut
from studio.project import Episode
from studio.renderer import folder
from studio.verify import verify


def test_scale_does_not_relax_master_verification(tmp_path):
    ep = Episode("habakkuk", build_root=tmp_path)
    for scale in (0, 100, 150):
        with pytest.raises(ValueError, match="Preview scale"):
            verify(ep, Path("missing.mp4"), proof_scale=scale)


@pytest.mark.skipif(
    not all(shutil.which(os.environ.get(cmd.upper(), cmd)) for cmd in ["ffmpeg", "ffprobe"]),
    reason="Requires FFmpeg and FFprobe",
)
def test_decoded_color_clock_and_preview_boundary(tmp_path):
    ep = Episode("habakkuk", build_root=tmp_path)
    ep.total = 48
    ep.shots = [replace(ep.select("ice")[0], start=0, end=48)]
    dest = folder(ep, ep.shots[0], 10, 1)
    dest.mkdir(parents=True)
    for i in range(ep.total):
        img = Image.new("RGB", ep.size(10), (32 + i, 48 + i, 68 + i))
        img.save(dest / f"{1 + i:04d}.png")
    wave = np.sin(2 * np.pi * 440 * np.arange(ep.mix_samples) / ep.sr) * 0.17
    track = ep.path("audio", "master.wav")
    track.parent.mkdir()
    sf.write(track, np.stack([wave, wave], axis=1), ep.sr)
    with pytest.raises(ValueError, match="receipt"):
        cut(ep, ep.shots, 10, 1, clean=True)
    movie = cut(ep, ep.shots, 10, 1, clean=True, external_mix=track)
    with pytest.raises(ValueError, match="Expected 1080"):
        verify(ep, movie)
    result = verify(ep, movie, proof_scale=10)
    assert result["kind"] == "preview"
    assert result["primaries"] == "bt709" and result["decoded_frames"] == 48
    assert result["samples_per_channel"] == 96000 and result["duration"] == 2
    assert result["brightness"]["review_count"] == 0
    ep.width, ep.height = ep.size(10)
    assert verify(ep, movie)["kind"] == "master"
