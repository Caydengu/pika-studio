"""An image change is evidence to inspect, never an automatic cut decision."""

import numpy as np
import pytest
from research.audit import signal_study as study


def synthetic(values):
    for value in values:
        yield np.full((96, 96), value, np.uint8)


def test_isolate_boundary_and_exclude_it_from_continuous_motion():
    data = study.measure(synthetic([8] * 24 + [80] * 24), 24, cuts=[24])
    assert data["peaks"] == [dict(frame=24, seconds=1.0, change=72.0)]
    assert data["pairs"] == 36 and data["within_pairs"] == 24
    assert data["within"]["p90"] == 0
    assert data["all"]["p90"] == 72
    assert data["at_boundary"] == [dict(frame=24, seconds=1.0, change=72.0)]


def test_brightness_surge_is_one_candidate_not_a_cut():
    data = study.measure(synthetic([15] * 9 + [255] + [15] * 30), 24)
    assert len(data["peaks"]) == 1
    assert data["peaks"][0]["frame"] == 9
    assert data["at_boundary"] == [] and data["within"] is None


@pytest.mark.parametrize(
    "fps,cuts", [(0, []), (25, []), (24, [1, 1]), (24, [0]), (24, [-1]), (24, [60]), (24, [50, 10])]
)
def test_clock_and_boundaries(fps, cuts):
    with pytest.raises(ValueError):
        study.measure(synthetic([0] * 60), fps, cuts=cuts)


def test_empty_or_very_short_stream():
    with pytest.raises(ValueError):
        study.measure(synthetic([0] * 5), 24)
    result = study.measure(synthetic([0] * 60), 24, cuts=[10, 20, 30, 40, 50])
    assert result["within_pairs"] == 0
    assert result["within"] is None


def test_variation_and_uninterrupted_view_summary():
    data = study.measure(synthetic([0] * 24 + [20] * 24), 24, cuts=[24])
    assert data["sensitivity"]["18"] == {"peaks": 1, "marked": 1}
    assert data["sensitivity"]["24"] == {"peaks": 0, "marked": 0}
    assert [(v["first"], v["exclusive"], v["half_second_median"]) for v in data["views"]] == [
        (0, 24, 0),
        (24, 48, 0),
    ]
    data = study.measure(synthetic([1, 2, 3, 4, 5, 6, 7, 8, 9]), 8, cuts=[1])
    assert data["views"][0]["largest_step"] is None
    assert data["views"][1]["step_frame"] == 2
    assert data["views"][1]["p90"] == 4
