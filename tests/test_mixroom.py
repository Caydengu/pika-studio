"""Listening notes, fixed trim, sample clock, plate count and portable markup."""

from base64 import b64decode
from io import BytesIO
import json
from types import SimpleNamespace

import cv2
import numpy as np
import pytest
import soundfile as sf

from studio import mixroom as m
from studio.project import Episode, read, ff


def fixture(tmp, frames=49):
    ep = SimpleNamespace(fps=24, sr=48000, total=frames, mix_samples=frames * 2000)
    t = np.arange(ep.mix_samples, dtype=float) / ep.sr
    y = np.column_stack([np.sin(2 * np.pi * t * f) for f in [223, 367]]) * 0.69
    files = {}
    for name, scale in [("dialogue", 1), ("foley", -0.5), ("master", 0.5)]:
        path = tmp / (name + ".wav")
        sf.write(path, y * scale, ep.sr, subtype="PCM_24" if name == "master" else "FLOAT")
        files[path.name] = path
    return ep, files


@pytest.mark.parametrize("episode", ["habakkuk@feature", "greenwich"])
def test_director_cues_are_on_the_episode_clock(episode):
    ep = Episode(episode)
    rows = m.sections(read(ep.home / "edit/listen.json"), ep.total)
    assert rows[0][:3] == [0, ep.total, "Whole film"]
    assert rows[1][0] == 0 and rows[-1][1] == ep.total


@pytest.mark.parametrize(
    "scene",
    [
        [-1, 24, "A", "Hear it"],
        [True, 29, "A", "Hear it"],
        [0, 23, "A", "Hear it"],
        [1, 47, "A", "Hear it"],
        [0, 29, "Whole film", "Hear it"],
        [0, 29, "A", ""],
        [0, 29, "", "Text"],
        [0, 30, "A", "\n"],
        [0, 30, "Try again"],
        {"start": 0},
    ],
)
def test_passages_do_not_accept_impossible_loops(scene):
    with pytest.raises(ValueError):
        m.sections(dict(title="Film", guide="Listen", scenes=[scene]), 36)


def test_shared_trim_includes_cancellation_and_master_is_lossless(tmp_path):
    ep, sounds = fixture(tmp_path)
    out = BytesIO()
    rows, trim = m.audio(out, ep, sounds)
    assert [r["label"] for r in rows] == ["Voice", "Effects", "Master"]
    assert 0.80 < trim < 0.81
    raw = out.getvalue().split(b'id="a2"')[1].split(b">")[1].split(b"<")[0]
    actual, sr = sf.read(BytesIO(b64decode(raw)))
    expected, _ = sf.read(sounds["master.wav"])
    assert sr == 48000 and np.array_equal(actual, expected)
    assert len(rows[0]["wave"]) == ep.total
    assert rows[0]["wave"][0] > rows[1]["wave"][0] > 0
    assert m.wave(np.zeros((4000, 2))) == [0, 0]


def test_incorrect_sum_stops_export(tmp_path):
    ep, sounds = fixture(tmp_path)
    sf.write(sounds["master.wav"], np.zeros((ep.mix_samples, 2)), ep.sr, subtype="PCM_24")
    with pytest.raises(ValueError, match="sum"):
        m.audio(BytesIO(), ep, sounds)


def test_movie_is_read_through_partial_last_second(tmp_path):
    src = tmp_path / "visual.mp4"
    ff("-f", "lavfi", "-i", "color=c=orange:s=90x160:r=24", "-frames:v", "25", "-c:v", "libx264", src)
    out = BytesIO()
    assert len(m.picture(out, src, 25)) == 2
    raw = out.getvalue().split(b'id="p1"')[1].split(b">")[1].split(b"<")[0]
    im = cv2.imdecode(np.frombuffer(b64decode(raw), dtype=np.uint8), cv2.IMREAD_COLOR)
    assert im.shape == (1920, 1620, 3)
    assert im[80, 70, 2] > 225 and im[80, 400].max() < 8
    for n in (24, 26):
        with pytest.raises(ValueError, match="Movie length|Incomplete picture"):
            m.picture(BytesIO(), src, n)


def test_a_story_cannot_close_the_data_section(monkeypatch):
    injected = '</script><script>alert("x")</script>'
    plan = dict(title=injected, scenes=[[0, 24, injected, injected]])
    monkeypatch.setattr(m, "audio", lambda *a: ([], 1))
    monkeypatch.setattr(m, "picture", lambda *a: [])
    out = BytesIO()
    m.page(out, plan, SimpleNamespace(total=24), {}, None)
    page = out.getvalue().decode("utf8")
    assert injected not in page
    packet = page.split('id="data">')[1].split("</script>")[0]
    assert json.loads(packet)["scenes"][0][2] == injected


def test_no_replacement_or_incomplete_listening_page(tmp_path, monkeypatch):
    ep, sounds = fixture(tmp_path)
    out = tmp_path / "desk.html"
    out.write_bytes(b"keep")
    with pytest.raises(ValueError, match="new"):
        m.export(ep, tmp_path / "missing.mp4", out)
    assert out.read_bytes() == b"keep"

    def fail(stream, *_):
        stream.write(b"incomplete")
        raise ValueError("abort")

    monkeypatch.setattr(m, "page", fail)
    monkeypatch.setattr(m, "inputs", lambda *_: ({}, sounds))
    with pytest.raises(ValueError, match="abort"):
        m.export(ep, tmp_path / "missing.mp4", tmp_path / "next.html")
    assert not list(tmp_path.glob("*.tmp")) and not (tmp_path / "next.html").exists()


def test_a_parallel_export_cannot_replace_an_earlier_delivery(tmp_path, monkeypatch):
    ep, sounds = fixture(tmp_path)
    out = tmp_path / "desk.html"
    monkeypatch.setattr(m, "inputs", lambda *_: ({}, sounds))

    def race(handle, *_):
        handle.write(b"second")
        out.write_bytes(b"first")

    monkeypatch.setattr(m, "page", race)
    with pytest.raises(FileExistsError):
        m.export(ep, tmp_path / "missing.mp4", out)
    assert out.read_bytes() == b"first"
