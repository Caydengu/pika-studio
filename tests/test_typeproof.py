"""Decoded typography checks with independent upper and lower luminance changes."""

from base64 import b64decode
import os
import re
import shutil
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from studio import graphics, titles, typeproof as tp
from studio.project import ROOT, digest, ff, write


@pytest.fixture
def ep(tmp_path):
    write(tmp_path / "edit/captions.json", [[1, 10, "Sea"], [11, 21, "Sea"]])
    labels = [dict(first=a, stop=b, text="Sky") for a, b in [(0, 11), (12, 22)]]
    write(tmp_path / "episode.json", dict(editorial_labels=labels))
    return SimpleNamespace(
        name="test",
        variant=None,
        total=22,
        fps=10,
        width=270,
        height=480,
        home=tmp_path,
        lines=[dict(text="Sea Sea")],
        data=dict(editorial_labels=labels),
        output=lambda path: path,
    )


@pytest.fixture
def movie(ep):
    if not all(shutil.which(os.environ.get(k.upper(), k)) for k in ("ffmpeg", "ffprobe")):
        pytest.skip("Requires FFmpeg and FFprobe")
    path = ep.home / "ice <sky>.mp4"
    frames = []
    for n in range(ep.total):
        frame = np.zeros((ep.height, ep.width, 3), np.uint8)
        if n in (0, 21):
            frame[:180] = 252
        if n in (4, 16):
            frame[260:] = 252
        graphics.labels(ep, n, frame)
        if 1 <= n < 10 or 11 <= n < 21:
            titles.burn(frame, "Sea")
        frames.append(frame.tobytes())
    ff(
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        "270x480",
        "-framerate",
        ep.fps,
        "-i",
        "pipe:0",
        "-filter_threads",
        1,
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-threads",
        1,
        "-crf",
        15,
        path,
        input=b"".join(frames),
    )
    return path


def test_every_hold_and_actual_phone_crops(ep, movie):
    out = ep.home / "review.html"
    linked = ep.home / "copy.mp4"
    linked.hardlink_to(movie)
    holds = tp.report(ep, movie, out, width=180)
    assert [(h.context, h.frame) for h in holds] == [(False, 4), (False, 16), (True, 0), (True, 21)]
    html = out.read_text()
    assert "ice &lt;sky&gt;" in html and digest(movie) in html and "No cut receipt" in html
    assert "00:00:02.100 · f21" in html and "Hold 12–21" in html
    images = re.findall(r'data:image/png;base64,([^"]+)', html)
    assert len(images) == 4
    for encoded in images:
        crop = cv2.imdecode(np.frombuffer(b64decode(encoded), np.uint8), cv2.IMREAD_COLOR)
        assert crop.shape[1] == 180 and crop[0, 0, 1] > 230
        assert any(np.array_equal(crop, h.crop) for h in holds)
    tp.report(ep, linked, out)
    assert "copy.mp4" in out.read_text()


def test_local_gap_ignores_unrelated_highlight_and_keeps_first_tie():
    size = (270, 480)
    image = np.zeros((480, 270, 3), np.uint8)
    titles.burn(image, "Sea")
    image[:, :40] = 255
    hold = tp.Hold(titles.Cue(1, 3, "Sea"), False, 1)
    tp._scan([hold], size, size, [image * 0, image, image, image * 0])
    assert hold.frame == 1 and hold.score > 100
    mask = tp._mask("Sea", False, size, size)
    crop = image[mask.band]
    crop[mask.ring] = 255
    assert mask.score(crop) < 0


@pytest.mark.parametrize(
    ("key", "value", "reason"),
    [
        ("total", 21, "consecutive frames"),
        ("fps", 12, "consecutive frames"),
        ("height", 488, "dimensions"),
    ],
)
def test_wrong_movie_preserves_previous_report(ep, movie, key, value, reason):
    out = ep.home / "proof.html"
    out.write_text(tp.MARKER + " previous")
    setattr(ep, key, value)
    with pytest.raises(ValueError, match=reason):
        tp.report(ep, movie, out)
    assert out.read_text() == tp.MARKER + " previous"


def test_decode_count_independent_of_probe(movie):
    for n, reason in [(21, "Extra decoded"), (23, "Short decode")]:
        with pytest.raises(ValueError, match=reason):
            list(tp._decode(movie, (180, 320), n))


def test_no_aliases_or_source_overwrites(ep, movie):
    path = ep.home / "user.html"
    path.write_text("keep")
    alias = ep.home / "alias.html"
    alias.symlink_to(path)
    folder = ep.home / "alias"
    folder.symlink_to(ep.home, target_is_directory=True)
    hard = ep.home / "hard.html"
    hard.hardlink_to(path)
    for out in (
        movie,
        ROOT / "episodes/x.html",
        ROOT / "review/index.html",
        alias,
        folder / "proof.html",
        hard,
    ):
        with pytest.raises(ValueError):
            tp.report(ep, movie, out)
    hard.unlink()
    with pytest.raises(ValueError, match="new name"):
        tp.report(ep, movie, path)
    assert path.read_text() == "keep"
    linked = ep.home / "alias.mp4"
    linked.symlink_to(movie)
    with pytest.raises(ValueError, match="aliases"):
        tp.report(ep, linked, ep.home / "proof.html")


def test_receipt_required_or_damaged(ep, movie):
    ep.size = lambda percent: (270, 480)
    out = ep.home / "review.html"
    with pytest.raises(ValueError, match="Missing cut receipt"):
        tp.report(ep, movie, out, require_receipts=True)
    write(movie.with_suffix(".cut.json"), {"inputs": {}})
    with pytest.raises(ValueError, match="Damaged cut receipt"):
        tp.report(ep, movie, out)
    assert not out.exists()


def test_preview_flags_changed_plate_and_refuses_wrong_movie(ep, movie):
    inputs = dict(tp._inputs(ep), episode=ep.name, variant=None, size=[270, 480], mode="captioned")
    inputs["style"]["label"] = "old"
    receipt = dict(inputs=inputs, movie_sha256=digest(movie))
    path = movie.with_suffix(".cut.json")
    write(path, dict(receipt, receipt_sha256=tp.fingerprint(receipt)))
    out = ep.home / "review.html"
    tp.report(ep, movie, out)
    assert "Plate inputs differ (label style)" in out.read_text()
    receipt["movie_sha256"] = "wrong"
    write(path, dict(receipt, receipt_sha256=tp.fingerprint(receipt)))
    with pytest.raises(ValueError, match="Movie differs"):
        tp.report(ep, movie, out)


def test_mid_scan_change_discards_report(ep, movie, monkeypatch):
    original = tp._scan

    def changed(*args):
        original(*args)
        write(ep.home / "edit/captions.json", [])

    monkeypatch.setattr(tp, "_scan", changed)
    out = ep.home / "new.html"
    with pytest.raises(ValueError, match="plate inputs changed"):
        tp.report(ep, movie, out)
    assert not out.exists()


def test_preview_checks_the_plate_fields_and_display_width(ep, movie):
    inputs = dict(tp._inputs(ep), episode=ep.name, variant=None, size=[270, 480], mode="captioned")
    inputs["style"] = []
    receipt = dict(inputs=inputs, movie_sha256=digest(movie))
    write(movie.with_suffix(".cut.json"), dict(receipt, receipt_sha256=tp.fingerprint(receipt)))
    out = ep.home / "report.html"
    with pytest.raises(ValueError, match="Missing style"):
        tp.report(ep, movie, out)
    with pytest.raises(ValueError, match="phone width"):
        tp.report(ep, movie, out, width=210.5)
    assert not out.exists()
