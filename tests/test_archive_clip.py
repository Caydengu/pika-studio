"""A transfer's own presentation clock governs the insert, including shortened edits."""

import csv
from fractions import Fraction
import json
import subprocess

import pytest

from studio import archive_clip as clip
from studio.project import digest, executable, read
from test_records import desk as desk, make


def transfer(pts=(1000, 1050, 1200, 1450, 1800), duration=100, base="1/1000"):
    return dict(
        streams=[dict(width=96, height=64, time_base=base)],
        frames=[dict(pts=p, duration=duration, width=96, height=64) for p in pts],
    )


def variable(path):
    """Six uneven frames with leading audio and the first video picture at PTS 1000."""
    subprocess.run(
        [
            executable("ffmpeg"),
            "-v",
            "error",
            "-n",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=d=0.6:s=96x64:r=10",
            "-f",
            "lavfi",
            "-i",
            "sine=d=2:f=320",
            "-vf",
            "settb=1/1000,setpts=1000+N*N*50",
            "-enc_time_base",
            "1:1000",
            "-fps_mode",
            "passthrough",
            "-c:v",
            "ffv1",
            "-c:a",
            "pcm_s16le",
            "-threads",
            "2",
            str(path),
        ],
        check=True,
    )
    return path


def test_boundary_and_original_order():
    source = clip.clock(transfer())
    d = clip.sample(source, [0, 800], 10)
    assert d["source_duration"] == "9/10"
    assert d["source_start_pts"] == 1000
    assert [q["source_frame"] for q in d["frames"]] == [2, 2, 3, 3, 4, 4, 4, 4]
    assert d["held"] == 5 and d["skipped"] == 1 and d["trailing_skips"] == 0
    assert d["frames"][0]["sample_seconds"] == "1/20"
    short = clip.sample(source, [0, 800], 10, count=8, trim=[3, 7])
    assert [(x["pts"], x["parent_frame"], x["sample_seconds"]) for x in short["frames"]] == [
        (x["pts"], x["parent_frame"], x["sample_seconds"]) for x in d["frames"][3:7]
    ]
    assert short["frames"][0]["output"] == 1 and not short["frames"][0]["held"]
    assert short["held"] == 2


def test_no_approximate_end_frame():
    data = transfer(duration=None)
    d = clip.clock(data)
    assert d["end_basis"] == "last start only"
    with pytest.raises(ValueError, match="extends beyond"):
        clip.sample(d, [0, 801], 10)
    data["streams"][0].update(start_pts=1000, duration_ts=905)
    assert clip.clock(data)["end_pts"] == 1905


def test_fractional_edge_and_exact_half_frame():
    pts = list(range(0, 741 * 512, 512))
    src = clip.clock(transfer(pts, 512, "1/12288"))
    whole = clip.sample(src, [13042, 29875], 24)
    assert [whole["frames"][i]["source_frame"] for i in [0, -1]] == [314, 717]
    assert len(whole["frames"]) == 404 and whole["skipped"] == whole["held"] == 0
    tail = clip.sample(src, [15417, 16417], 24)
    assert tail["skipped"] == 0 and tail["partial_edges"] == [
        dict(edge="out", source_frame=395, overlap_seconds="1/3000")
    ]
    first = clip.sample(src, [15416, 16416], 24)
    assert first["skipped"] == 0 and first["partial_edges"] == [
        dict(edge="in", source_frame=370, overlap_seconds="1/1500")
    ]
    assert len(clip.sample(src, [0, 150], 10)["frames"]) == 1


def test_clock_partition():
    # Include a negative time origin, a short exposure between longer holds and a cut in a hold.
    src = clip.clock(
        transfer([-37, -15, -12, -6, 15, 81, 115, 152, 175, 187, 195, 207, 218, 292, 362], 100)
    )
    for start in (0, 4, 12, 75, 127):
        for stop in (198, 302, 428):
            for fps in (8, 24, 25, 30, 60):
                d = clip.sample(src, [start, stop], fps)
                rows = d["frames"]
                assert all(x["skipped"] >= 0 for x in rows)
                assert d["skipped"] >= 0
                assert d["held"] == len(rows) - len(set(r["pts"] for r in rows))
                a, b = d["source_window"]
                assert b - a + 1 == len(rows) - d["held"] + d["skipped"] + len(d["partial_edges"])
                for r in rows:
                    i = r["source_frame"] - 1
                    tick = src["pts"][0] + 1000 * Fraction(r["sample_seconds"])
                    assert src["pts"][i] <= tick < (src["pts"] + [src["end_pts"]])[i + 1]


@pytest.mark.parametrize("p", [(4, 4), (7, 3), (None, 4), (0, "3")])
def test_bad_clock(p):
    with pytest.raises(ValueError, match="timestamps"):
        clip.clock(transfer(p))


@pytest.mark.parametrize(
    "change",
    [
        dict(field_order="tt"),
        dict(side_data_list=[dict(rotation=90)]),
        dict(time_base="0/1"),
        dict(time_base="1/0"),
    ],
)
def test_unresolved_transfer(change):
    info = transfer()
    info["streams"][0].update(change)
    if change.get("field_order"):
        info["frames"][2]["interlaced_frame"] = 1
    with pytest.raises(ValueError):
        clip.clock(info)


@pytest.mark.parametrize(
    "span,fps,count",
    [
        ([0, 901], 10, None),
        ([0, 800], 10, 9),
        ([0, 800], True, None),
        ([-1, 5], 10, None),
        ([1, 1], 10, None),
        ([0, 5], 24, None),
    ],
)
def test_wrong_clocks(span, fps, count):
    with pytest.raises(ValueError):
        clip.sample(clip.clock(transfer()), span, fps, count=count)


def test_real_uneven_transfer(tmp_path):
    src = variable(tmp_path / "old copy.mkv")
    out = tmp_path / "source 100%" / "insert"
    clip.main(
        ["--file", str(src), "--interval", "0", "800", "--fps", "10", "--out", str(out), "--plates"]
    )
    clip.main(["--verify", str(out), "--file", str(src)])
    data = clip.verify(out, src)
    assert data["plates"] and data["audio"] is False and data["skipped"] == 1
    assert data["source_video"]["width"] == 96
    assert sorted(p.name for p in out.iterdir()) == [
        "frames",
        "frames.csv",
        "index.html",
        "manifest.json",
    ]
    with (out / "frames.csv").open() as index:
        assert [int(r["pts"]) for r in csv.DictReader(index)] == [
            1050,
            1050,
            1200,
            1200,
            1450,
            1450,
            1450,
            1450,
        ]
    p = out / "frames" / "000001.png"
    q = p.with_name("000002.png")
    assert digest(p) == digest(q) and not p.samefile(q)
    assert "data:image/jpeg;base64," in (out / "index.html").read_text()
    assert str(tmp_path) not in (out / "index.html").read_text()
    with pytest.raises(ValueError, match="fresh review"):
        clip.review(src, [0, 800], 10, out)
    p.write_bytes(b"replaced")
    with pytest.raises(ValueError, match="PNG changed"):
        clip.verify(out, src)


def test_ledger_and_trim(desk, tmp_path):
    root, doc = desk
    file = variable(root / "assets/report/video.mkv")
    doc["archives"]["first"].update(
        media="film",
        file="assets/report/video.mkv",
        sha256=digest(file),
        interval=[0, 1000],
        subject="The pier </header><script>evil()</script>",
        treatment="Real-time playback. Silent.",
    )
    doc["shots"][0]["frames"] = 24
    ep = make(desk)
    data = clip.registered(ep, "first", tmp_path / "review")
    assert len(data["frames"]) == 24 and data["record"]["identifier"] == "Box 17"
    assert "<script>" not in (tmp_path / "review/index.html").read_text()
    assert not data["plates"]
    assert data == clip.verify(tmp_path / "review", ep.home / "assets/report/video.mkv")
    write = tmp_path / "review/frames.csv"
    write.write_text("wrong")
    with pytest.raises(ValueError, match="Review files changed"):
        clip.verify(tmp_path / "review", ep.home / "assets/report/video.mkv")


def test_wrong_kind(desk, tmp_path):
    ep = make(desk)
    with pytest.raises(ValueError, match="archival film"):
        clip.registered(ep, "first", tmp_path / "none")
    assert not (tmp_path / "none").exists()


def test_change_and_alias(tmp_path):
    src = variable(tmp_path / "vfr.mkv")
    alias = tmp_path / "other.mkv"
    alias.symlink_to(src)
    with pytest.raises(ValueError, match="regular local"):
        clip.review(alias, [0, 800], 10, tmp_path / "out")
    out = tmp_path / "review"
    clip.review(src, [0, 800], 10, out)
    src.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Different transfer"):
        clip.verify(out, src)
    info = read(out / "manifest.json")
    info["skipped"] = 111
    (out / "manifest.json").write_text(json.dumps(info))
    with pytest.raises(ValueError, match="Invalid insert"):
        clip.verify(out, src)
