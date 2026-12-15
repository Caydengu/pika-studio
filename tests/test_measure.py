"""Keep a physical measurement aligned to the rendered plate and out of the type."""

from dataclasses import replace
import numpy as np
import pytest
from PIL import Image
from studio.project import Episode, digest, write
from studio.graphics import spans, stroke, track
from studio.renderer import frame_ok, projection


def study(tmp_path):
    ep = Episode("habakkuk", build_root=tmp_path)
    shot = replace(
        ep.select("long")[0],
        start=24,
        end=48,
        locators={"aft": [-75, -300, 15.8], "fore": [-75, 300, 15.8]},
    )
    ep.shots = [shot]
    ep.data.pop("label_clearance", None)
    ep.data["events"] = {"length": 27}
    ep.data["measurements"] = [
        dict(shot=shot.id, a="aft", b="fore", metres=600, start="length", full=32, end=47)
    ]
    return ep, shot


def entry(path, shot, n, xy=None):
    pts = xy or dict(aft=[0.44, 0.62, 510], fore=[0.18, 0.13, 875])
    Image.new("RGB", (54, 96), (n, 34, 78)).save(path)
    write(
        path.with_suffix(".projection.json"),
        dict(frame=n, shot=shot.id, points=pts, sha256=digest(path)),
    )


def test_reference_length_and_consistent_hold(tmp_path):
    ep, shot = study(tmp_path)
    c = spans(ep)[0]
    assert c.start == 27 and c.full == 32
    for edit, key in (
        (dict(metres=610), "coordinates"),
        (dict(start=10), "hold"),
        (dict(full=45), "hold"),
        (dict(a="foo"), "anchors"),
        (dict(start="missing"), "event"),
    ):
        before = ep.data["measurements"]
        ep.data["measurements"] = [dict(before[0], **edit)]
        with pytest.raises(ValueError, match=key):
            spans(ep)
        ep.data["measurements"] = before
    ep.data["measurements"] *= 2
    with pytest.raises(ValueError, match="one measurement"):
        spans(ep)


def test_cache_requires_matching_projection(tmp_path):
    _, shot = study(tmp_path)
    p = tmp_path / "0005.png"
    entry(p, shot, 5)
    assert frame_ok(tmp_path, shot, 5, (54, 96))
    assert projection(p, shot, 6) is None
    Image.new("RGB", (54, 96), (55, 2, 3)).save(p)
    assert not frame_ok(tmp_path, shot, 5, (54, 96))
    rp = p.with_suffix(".projection.json")
    for bad in ["{", "null", "[]", "{}"]:
        rp.write_text(bad)
        assert not frame_ok(tmp_path, shot, 5, (54, 96))
    rp.unlink()
    assert not frame_ok(tmp_path, shot, 5, (54, 96))
    assert frame_ok(tmp_path, replace(shot, locators={}), 5, (54, 96))


def test_timing_occlusion_and_jumps(tmp_path):
    ep, shot = study(tmp_path)
    files = [tmp_path / f"{n:04d}.png" for n in range(1, 25)]
    for i, p in enumerate(files, 1):
        entry(p, shot, i)
    result = track(ep, [shot], files)
    assert list(result) == list(range(27, 47))
    assert 0 < result[27][1] < result[30][1] < result[32][1] == 1
    assert result[32][2] == 1 and result[46][2] < 1
    for problem, key in (
        ([0.89, 0.62, 513], "social"),
        ([0.34, 0.62, -1], "behind"),
        ([0.49, 0.62, 510], "jumps"),
    ):
        entry(files[10], shot, 11, dict(aft=problem, fore=[0.18, 0.13, 875]))
        with pytest.raises(ValueError, match=key):
            track(ep, [shot], files)


@pytest.mark.parametrize("w", [270, 360, 540, 1080, 2160])
def test_line_is_visible_and_does_not_overprint_text(w):
    im = np.full((w * 16 // 9, w, 3), 16, np.uint8)
    uv = np.array([[0.47, 0.622], [0.185, 0.13]])
    stroke(im, uv, 1.0, 1.0, "nearly 2,000 feet.")
    assert im[:, :, 2].max() > 170
    assert im[round(len(im) * 0.4), :, 2].max() > 125
    assert np.all(im[round(len(im) * 0.66) :] == 16)
    with pytest.raises(ValueError, match="caption"):
        stroke(im, np.array([[0.14, 0.723], [0.8, 0.723]]), 1.0, 1.0, "That is too close.")


def test_uhd_and_proof_are_exclusive(tmp_path):
    from studio.verify import verify

    ep, _ = study(tmp_path)
    with pytest.raises(ValueError, match="master or a proof"):
        verify(ep, tmp_path / "never.mp4", proof_scale=50, uhd=True)


def test_protect_landmark_in_the_actual_camera(tmp_path):
    ep, shot = study(tmp_path)
    ep.data.pop("context_rules")
    ep.data["editorial_labels"] = [dict(first=24, stop=48, text="Proposed design")]
    ep.data["label_clearance"] = {"long": {"fore": 0.019}}
    files = [tmp_path / f"{n:04d}.png" for n in range(1, 25)]
    for i, p in enumerate(files, 1):
        entry(p, shot, i, dict(aft=[0.44, 0.62, 510], fore=[0.18, 0.18, 875]))
    assert track(ep, [shot], files)
    # Violates the label three frames before the length starts.
    entry(files[0], shot, 1, dict(aft=[0.44, 0.62, 510], fore=[0.18, 0.129, 875]))
    with pytest.raises(ValueError, match=r"fore.*24"):
        track(ep, [shot], files)
    entry(files[0], shot, 1, dict(aft=[0.44, 0.62, 510], fore=[0.18, 0.20, -1]))
    with pytest.raises(ValueError, match="behind"):
        track(ep, [shot], files)
    files[0].unlink()
    with pytest.raises(ValueError, match="projection"):
        track(ep, [shot], files)


@pytest.mark.parametrize(
    "case",
    [
        {"never": {"aft": 0.1}},
        {"long": {"moon": 0.03}},
        {"long": {"fore": 0.72}},
        {"long": {"fore": True}},
        {"long": {}},
    ],
)
def test_landmark_guard_names_and_units(case):
    ep = Episode("habakkuk")
    ep.data["label_clearance"] = case
    with pytest.raises(ValueError, match="clearance"):
        ep.validate()
