"""Compare projected hulls with an independent implementation."""

import cv2
import numpy as np
import pytest

from episodes.habakkuk.art.check_silhouette import outline, overlap, project


def test_fraction_is_relative_to_subject():
    hand = outline([(0, 0), (0, 1), (1, 1), (1, 1), (1, 0), (0.5, 0.5), (0, 0.2)])
    hat = outline([(0.75, 0), (0.75, 1), (2, 1), (2, 0)])
    assert len(hand) == 4
    assert overlap(hand, hat) == pytest.approx(0.25)
    assert overlap(hat, hand) == pytest.approx(0.20)
    assert overlap(hand, hand) == pytest.approx(1)
    for shift in [1, 2]:
        assert overlap(hand, [(x + shift, y) for x, y in hand]) == 0
    with pytest.raises(ValueError, match="nondegenerate"):
        outline([(0, 0), (0, 0), (0, 1), (0, 2)])


def test_displaced_and_nested_hulls():
    rng = np.random.default_rng(73)
    for _ in range(80):
        a = rng.random((25, 2), dtype=np.float32)
        b = (rng.random((33, 2)) * rng.uniform(0.1, 1.2) + rng.uniform(-1, 1, size=2)).astype(np.float32)
        ah, bh = cv2.convexHull(a), cv2.convexHull(b)
        area = cv2.intersectConvexConvex(ah, bh)[0]
        actual = overlap(outline(a.tolist()), outline(b.tolist()))
        assert actual == pytest.approx(area / cv2.contourArea(ah), abs=1e-6)


def test_behind_and_cropped_parts_are_not_a_safe_gap():
    from types import SimpleNamespace

    region = (
        SimpleNamespace(matrix_world=np.eye(4)),
        np.array([[1, 0, 1, 2], [0, 1, 1, 2], [0, 0, 1, 2]]),
    )
    assert len(project(np.eye(4), region)) == 3
    with pytest.raises(ValueError, match="behind"):
        project(-np.eye(4), region)
    with pytest.raises(ValueError, match="outside"):
        project(np.diag([3.0, 1.0, 1.0, 1.0]), region)
