"""Real H.264 fixture with inline cues, independent of the production episode."""

import json
import os
import shutil
import sys
from types import SimpleNamespace

import numpy as np
import pytest

from studio import caption_parity, titles
from studio.project import ff, write

pytestmark = pytest.mark.skipif(
    not all(shutil.which(os.environ.get(cmd.upper(), cmd)) for cmd in ("ffmpeg", "ffprobe")),
    reason="Requires FFmpeg and FFprobe",
)


@pytest.fixture
def ep(tmp_path):
    write(tmp_path / "edit" / "captions.json", [[1, 7, "Sea"], [7, 13, "The\nice"], [15, 21, "Sky"]])
    return SimpleNamespace(
        name="demo",
        total=22,
        width=540,
        height=960,
        home=tmp_path,
        fps=10,
        data={},
        lines=[{"text": "Sea The ice Sky"}],
    )


def _encode(ep, name, *, bad=False, fps=None, scale=50, count=None, flat=False):
    path = ep.home / f"{name}.mp4"
    w, h = ep.width * scale // 100, ep.height * scale // 100
    slot = {n: cue.text for cue in titles.load(ep) for n in range(cue.start, cue.end)}
    if bad:
        del slot[1]  # late entry
        slot[7] = "Sea"  # stale at an adjacent edit
        slot[13] = "The\nice"  # outstays cue by one
        slot[16] = "Sly"  # changed word
    y, x = np.indices((h, w))
    frames = []
    for n in range(count or ep.total):
        # A moving, nonuniform picture and a shared graphic in the subtitle band.
        gray = np.clip(90 + 50 * np.sin(0.012 * y - 0.08 * n) + 35 * np.sin(x * 0.06), 0, 255)
        frame = np.repeat(gray.astype(np.uint8)[:, :, None], 3, axis=2)
        frame[7 * h // 10 :, : w // 12] = (110, 200, 250)
        if flat:
            frame[:] = 246
        if name != "graphics" and n in slot:
            base = frame.copy()
            titles.burn(frame, slot[n])
            if bad and n == 4:  # shifted vertically
                frame = np.clip(base + np.roll(frame.astype(int) - base, 4, axis=0), 0, 255).astype(
                    np.uint8
                )
            if bad and n == 9:  # clipped
                frame[:, : w // 2] = base[:, : w // 2]
        frames.append(frame.tobytes())
    ff(
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{w}x{h}",
        "-framerate",
        fps or ep.fps,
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
        "-threads",
        2,
        "-preset",
        "fast",
        "-crf",
        18,
        path,
        input=b"".join(frames),
    )
    return path


def test_positive_and_injected_errors(ep):
    base = _encode(ep, "graphics")
    report = caption_parity.check(ep, _encode(ep, "good"), base)
    json.dumps(report, allow_nan=False)
    assert report["status"] == "pass"
    assert report["width"] == 270
    assert report["decoded_frames"] == ep.total
    expected = [None] + [0] * 6 + [1] * 6 + [None] * 2 + [2] * 6 + [None]
    assert [r["cue"] for r in report["frames"]] == expected
    assert [r["card"] for r in report["frames"]] == [n + 1 if n is not None else None for n in expected]
    assert [r["card"] for r in report["cues"]] == [1, 2, 3]
    assert report["cues"][1]["before"] == 6 and report["cues"][1]["after"] == 13
    broken = caption_parity.check(ep, _encode(ep, "bad", bad=True), base)
    assert broken["status"] == "fail"
    assert broken["failure_frames"] == [1, 4, 7, 9, 13, 16]
    assert broken["frames"][13]["issues"] == ["unexpected_pixels"]
    missing = caption_parity.check(ep, base, base)
    assert missing["failure_frames"] == [r["frame"] for r in report["frames"] if r["cue"] is not None]


def test_bright_scene_can_use_shadow_even_when_ink_matches_background(ep):
    report = caption_parity.check(
        ep, _encode(ep, "light", flat=True), _encode(ep, "graphics", flat=True)
    )
    assert report["status"] == "pass"
    assert report["frames"][1]["ink"]["relative_error"] is None
    assert report["frames"][1]["edge"]["relative_error"] is not None


def test_undetectable_overlay_requires_review(ep, monkeypatch):
    def faint(text, width, height):
        y, remain, colour = original(text, width, height)
        return y, 1 - (1 - remain) * 0.01, colour * 0.01

    original = titles.plate
    monkeypatch.setattr(titles, "plate", faint)
    base = _encode(ep, "graphics")
    report = caption_parity.check(ep, _encode(ep, "faint"), base)
    assert report["status"] == "review"
    assert report["review_frames"] == report["low_contrast_frames"]
    assert len(report["review_frames"]) == 18


@pytest.mark.parametrize(
    ("options", "reason"),
    [
        ({"fps": 12}, "consecutive frames"),
        ({"count": 21}, "consecutive frames"),
        ({"scale": 40}, "Mismatched dimensions"),
    ],
)
def test_invalid_input(ep, options, reason):
    with pytest.raises(ValueError, match=reason):
        caption_parity.check(ep, _encode(ep, "bad", **options), _encode(ep, "graphics"))


def test_repeated_timestamp_with_correct_average_rate(ep, monkeypatch):
    path = _encode(ep, "graphics")
    real_probe = caption_parity.subprocess.check_output

    def duplicate(*args):
        data = json.loads(real_probe(*args))
        data["packets"][3]["pts"] = data["packets"][2]["pts"]
        return json.dumps(data)

    monkeypatch.setattr(caption_parity.subprocess, "check_output", duplicate)
    with pytest.raises(ValueError, match="consecutive frames"):
        caption_parity.check(ep, path, path)


def test_cli_invalidates_previous_report_on_incomplete_retry(ep, monkeypatch):
    path = ep.home / "report.json"
    base = _encode(ep, "graphics")
    caps = _encode(ep, "good")

    def load(name, variant):
        assert name == ep.name and variant == "wide"
        ep.variant = variant
        return ep

    monkeypatch.setattr(caption_parity, "Episode", load)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "caption_parity",
            str(caps),
            str(base),
            "--episode",
            ep.name,
            "--out",
            str(path),
            "--variant",
            "wide",
        ],
    )
    assert caption_parity.main() == 0
    assert json.loads(path.read_text())["status"] == "pass"
    assert json.loads(path.read_text())["variant"] == "wide"
    _encode(ep, "good", bad=True)
    assert caption_parity.main() == 1
    assert json.loads(path.read_text())["status"] == "fail"
    _encode(ep, "good", count=19)
    with pytest.raises(SystemExit) as error:
        caption_parity.main()
    assert error.value.code == 2
    assert json.loads(path.read_text())["status"] == "invalid"
