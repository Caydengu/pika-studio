"""A single timing change must stay in the same cut and on its camera anchors."""

from base64 import b64decode
from io import BytesIO
import json
import re
import shutil
import subprocess

import numpy as np
from PIL import Image
import pytest
import soundfile as sf

from studio import line_test as lines
from studio.graphics import spans
from studio.project import Episode, digest, read


@pytest.fixture
def ep(tmp_path):
    return Episode("habakkuk@feature", build_root=tmp_path)


def test_exact_seek_and_endpoints(ep):
    (span,) = spans(ep)
    before, mark, full, after = 555, 563, 586, 613
    seq = {n: lines.curves(span, n, 6) for n in range(514, 752)}
    for n in (before, full, after, mark, full, before):
        assert lines.curves(span, n, 6) == seq[n]
    assert seq[before] == seq[after] == [None] * 3
    assert seq[full] == [(1.0, 1.0)] * 3 and seq[612] == [(1.0, 0.25)] * 3
    assert [round(k[0] * 100, 1) for k in seq[mark]] == [16.5, 25.8, 1.8]
    assert [round(k[0] * 100, 1) for k in seq[572]] == [57.2, 54.8, 41.0]
    assert seq[561][2] is None and seq[562][2][1] == pytest.approx(1 / 3)
    for n in range(586, 613):
        assert len(set(seq[n])) == 1


@pytest.mark.parametrize("delay", [False, True, -1, 0, 30, 31, 1.2])
def test_impossible_delay(ep, delay):
    with pytest.raises(ValueError, match="Delay"):
        lines.curves(spans(ep)[0], 563, delay)


def test_screen_and_reject_changed_baseline(ep):
    (span,) = spans(ep)
    shot = ep.select("long")[0]
    src = BytesIO()
    Image.new("RGB", (54, 96), (50, 62, 74)).save(src, "PNG")
    ends = np.array([[0.54, 0.64], [0.225, 0.174]])
    mark = (ends, *lines.curves(span, 563, 6)[0])
    mat, row = lines._render(ep, shot, 563, src.getvalue(), {563: "A runway"}, mark, span, 6)
    a, b, c = np.split(mat, 3, axis=1)
    assert a.shape == (1024, 576, 3) and min(row["changed_pixels"]) > 50
    assert row["endpoints"] == ends.tolist()
    assert np.array_equal(a[697:], b[697:]) and np.array_equal(a[697:], c[697:])
    with pytest.raises(ValueError, match="differs"):
        lines._render(ep, shot, 563, src.getvalue(), {}, (ends, 0.5, 1.0), span, 6)


def test_preserve_key_and_local_only(tmp_path):
    clip = tmp_path / "images.mp4"
    clip.write_bytes(b"shared media")
    path = tmp_path / "test.html"
    record = dict(episode="bad</script><script>oops", movie=digest(clip))
    lines.save(path, record, clip)
    raw = path.read_text()
    assert record["episode"] not in raw and str(tmp_path) not in raw
    assert (
        json.loads(raw.split('id="timing" type="application/json">')[1].split("</script>")[0]) == record
    )
    assert "default-src 'none'" in raw and "localStorage" not in raw
    assert b64decode(re.search('data:video/mp4;base64,([^"]+)', raw)[1]) == clip.read_bytes()
    assert read(path.with_suffix(".json")) == record
    with pytest.raises(ValueError, match="new HTML"):
        lines.save(path, record, clip)
    clip.write_bytes(b"new")
    with pytest.raises(ValueError, match="Media no longer"):
        lines.save(tmp_path / "new.html", record, clip)


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg required")
def test_encode_triptych_on_a_sample_boundary(ep, tmp_path):
    """Check an edit ending between two AAC packets."""
    target = tmp_path / "proof.mp4"
    sound = ep.path("audio", "master.wav")
    sound.parent.mkdir(parents=True)
    sf.write(sound, np.zeros((60000, 2)), ep.sr)
    start, stop = 4, 13
    cmd = lines._command(ep, start, stop, target)
    raw = bytes((stop - start) * 1728 * 1024 * 3)
    subprocess.run(cmd, input=raw, check=True)
    received = lines._decoded(target, 24, 9, 18000, spans(ep)[0], start)
    assert received["max_mean_outside"] == 0 and received["samples"] == 18000
    with pytest.raises(ValueError, match="clock"):
        lines._decoded(target, 24, 9, 18001, spans(ep)[0], start)
    with pytest.raises(ValueError, match="extra frame"):
        lines._decoded(target, 24, 8, 18000, spans(ep)[0], start)
