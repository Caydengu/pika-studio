"""Check an independent pinhole model and negative controls on exchanged camera samples."""

import copy
import math

import numpy as np
import pytest

from studio import lens_match as lens
from studio.project import digest


def shot():
    targets = [(x, y, -z) for x in (-0.6, 0.6) for y in (-0.27, 0.27) for z in (5, 23)]
    data = dict(
        schema="pika-lens-v1",
        size_px=[3840, 1920],
        camera="test",
        gate_mm=[36, 18],
        targets_m=targets,
        frames=[],
    )
    for n in [1, 2]:
        pos = [n * 0.1, 0.0, 0.0]
        matrix = np.eye(4)
        matrix[:3, 3] = pos
        px = [
            (1728 + (x - pos[0]) * 3840 / z, 810.24 - y * 3840 / z)
            for x, y, zz in targets
            for z in [-zz]
        ]
        row = dict(
            focus_m=80.0,
            position=pos,
            world=matrix.tolist(),
            frame=n,
            shift=[0.05, -0.039],
            lens_mm=36,
            targets_px=px,
        )
        data["frames"].append(row)
    return data


def test_check_offset_and_roll():
    data = shot()
    truth = lens.table(data)
    observed = {}
    for q in data["frames"]:
        px = lens.project(q, [3840, 1920], 36, data["targets_m"])
        assert np.allclose(px, np.asarray(q["targets_px"]))
        other = lens.project(q | dict(shift=[0, 0]), [3840, 1920], 36, data["targets_m"])
        observed.update({(q["frame"], i): point for i, point in enumerate(other, 1)})
    result = lens.compare(truth, observed)
    assert result["samples"] == 16
    assert result["rms_px"] == pytest.approx(math.hypot(192, 149.76))
    # With a quarter turn of roll local right is world positive Y.
    transform = [[0, -1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    r = dict(position=[0, 0, 0], world=transform, lens_mm=36, shift=[0, 0])
    got = lens.project(r, [1200, 600], 36, [[0, 0.5, -5], [0.5, 0, -5]])
    assert np.allclose(got, [[720, 300], [600, 420]])


def test_read_table_out_of_order_and_find_one_bad_pixel(tmp_path):
    samples = lens.table(shot())
    text = lens.csv_text(samples).splitlines()
    path = tmp_path / "samples.csv"
    path.write_text("\n".join([text[0], *text[:0:-1]]))
    measured = lens.parse(path)
    assert lens.compare(samples, measured)["max_px"] == 0
    measured[2, 4] = (samples[2, 4][0], samples[2, 4][1] + 1.0)
    result = lens.compare(samples, measured)
    assert result == dict(max_px=1.0, rms_px=0.25, samples=16, frame=2, target=4)
    measured.pop((2, 7))
    with pytest.raises(ValueError, match="exactly once"):
        lens.compare(samples, measured)


@pytest.mark.parametrize("suffix", ["1,1,1,1\n1,1,3,3", "1,1,nan,10", "1,1,1,inf", "1,3,4", "x,3,4,2"])
def test_bad_rows(tmp_path, suffix):
    f = tmp_path / "test.csv"
    f.write_text("frame,target,u_px,v_px\n" + suffix)
    with pytest.raises(ValueError):
        lens.parse(f)


@pytest.mark.parametrize("problem", ["translation", "reflection", "scale", "nan", "behind", "outside"])
def test_bad_transform(problem):
    s = shot()
    r = s["frames"][0]
    if problem == "translation":
        r["position"][0] += 1
    elif problem == "reflection":
        r["world"][0][0] = -1
    elif problem == "scale":
        r["world"][0][0] = 2
    elif problem == "nan":
        r["world"][1][1] = np.nan
    elif problem == "behind":
        s["targets_m"][0] = (0, 0, 1)
    elif problem == "outside":
        s["targets_m"][0] = (1000, 2000, -1)
    with pytest.raises(ValueError):
        lens.project(r, s["size_px"], s["gate_mm"][0], s["targets_m"])


def test_round_trip_gate(tmp_path):
    f = tmp_path / "clip.fbx"
    f.write_bytes(b"fixture")
    rt = dict(
        compared_frames=2,
        fbx_sha256=digest(f),
        filmback=[36, 18],
        worst={
            key: dict(error=0.0)
            for key in ("target_px", "position_m", "focus_m", "rotation_axis", "lens_mm", "shift")
        },
    )
    assert lens.verify(shot(), rt, f)["max_px"] < 1e-5
    for name in rt["worst"]:
        changed = copy.deepcopy(rt)
        changed["worst"][name]["error"] = 0.5
        with pytest.raises(ValueError, match=name):
            lens.verify(shot(), changed, f)
    f.write_bytes(b"changed")
    with pytest.raises(ValueError, match="reimport"):
        lens.verify(shot(), rt, f)


def test_scale_and_projection_are_independent():
    original = shot()
    scaled = copy.deepcopy(original)
    scaled["targets_m"] = (np.array(scaled["targets_m"]) * 100).tolist()
    for record in scaled["frames"]:
        record["position"] = (np.array(record["position"]) * 100).tolist()
        record["focus_m"] *= 100
        for i in range(3):
            record["world"][i][3] *= 100
        px = lens.project(record, scaled["size_px"], 36, scaled["targets_m"])
        np.testing.assert_allclose(px, record["targets_px"])
    for name, n in lens.distances(original).items():
        assert lens.distances(scaled)[name] == pytest.approx(n * 100)
    assert "lens_match.py" in lens.sources()
