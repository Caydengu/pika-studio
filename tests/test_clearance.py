"""Geometry for the moving-credit review, independently of installed Blender."""

from copy import deepcopy
import math

import numpy as np
import pytest

from studio.clearance import _collect
from studio.clearance_geometry import _box_gap, nearest, project_faces

LABEL = (0, 0, 2, 2)


@pytest.mark.parametrize(
    "points,gap",
    [
        (((-10, 1), (20, 1.01), (18, 1.02)), 0.0),
        (((-3, -2), (6, -2), (1, 8)), 0.0),
        (((0, 0), (-2, 1), (-4, 0)), 0.0),
        (((1, 1), (2, 1), (1, 2)), 0.0),
        (((3, 1), (3, 5), (3, -3)), 1.0),
        (((3, 3), (5, 5), (3, 3)), math.sqrt(2.0)),
        (((4, 2), (2, 4), (5, 5)), math.sqrt(2.0)),
        (((4, 2), (2, 4), (3, 3)), math.sqrt(2.0)),
        (((-30, -2), (30, -2), (0, -4)), 2.0),
        (((2.1, 2), (2.1, 2), (2.1, 2)), 0.1),
        (((-4, 6), (-5, 7), (-10, 6)), math.sqrt(32.0)),
    ],
)
def test_rectangle_distance(points, gap):
    triangle = np.array([points], float)
    for tri in (triangle, triangle[:, ::-1]):
        d, pair = nearest(tri, LABEL)
        assert math.sqrt(d) == pytest.approx(gap)
        if not gap:
            assert pair is None
        else:
            assert math.dist(*pair) == pytest.approx(gap)
            assert nearest(tri, LABEL, d * 0.99) is None
            assert nearest(tri, LABEL, d * 1.01)[0] == pytest.approx(d)
        assert _box_gap(tri.min(axis=(0, 1)), tri.max(axis=(0, 1)), LABEL) <= d + 1e-12


def test_negative_depth_and_gate():
    points = np.array([[0, 0, 0, 1], [1, 0, 0, 1], [0, 1, 0, 1]], float)
    ix = np.array([[0, 1, 2]])
    size = (120, 200)
    assert project_faces(points, ix, size).tolist() == [[[60.0, 100.0], [120.0, 100.0], [60.0, 0.0]]]
    for sign in (-1.0, 1.0):
        p = points.copy()
        p[1, 2] = sign * 2
        clipped = project_faces(p, ix, size)
        assert clipped.shape == (2, 3, 2) and clipped[:, :, 0].max() == 90.0
        p[:, 2] = sign * 2
        assert not len(project_faces(p, ix, size))
    points[1] = [1, 1, -0.5, -0.3]
    assert np.isfinite(project_faces(points, ix, size)).all()
    with pytest.raises(ValueError, match="Non-finite"):
        project_faces(points * np.nan, ix, size)


def test_nearest_does_not_borrow_wrong_face():
    triangles = np.array([[(8, 0), (10, 6), (3, 6)], [(0.5, 3), (0.5, 5), (0.1, 7)]], float)
    assert nearest(triangles, LABEL)[0] == 1
    assert nearest(triangles, LABEL, 0.001) is None


def test_current_edit_and_shutter_samples():
    jobs = [
        dict(
            shot="crossing",
            recipe="take",
            sha256="scene",
            frames=[11, 12],
            sizes=[[10, 20, [1, 2, 3, 4]]],
        )
    ]
    edits = [dict(intervals=[dict(recipe="take", positions=[[302, 11], [303, 12]], result_index=0)])]
    results = [
        dict(
            scene="scene",
            shot="crossing",
            recipe="take",
            shutter=0.5,
            rows=[
                dict(local=n, offset=t, vertices=4, results=[None if t < 0 else dict(gap=12 - n + t)])
                for n in [11, 12]
                for t in [-0.25, 0.0, 0.25]
            ],
        )
    ]
    r = _collect(jobs, deepcopy(edits), results)[0]["intervals"][0]
    assert r["absent_samples"] == [(302, -0.25), (303, -0.25)]
    assert r["closest"] == dict(frame=303, local=12, offset=0.0, gap=0.0)
    assert r["intersections"] == [303]
    results[0]["rows"].pop(1)
    with pytest.raises(ValueError, match="shutter"):
        _collect(jobs, edits, results)
