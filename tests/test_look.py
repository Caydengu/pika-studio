"""Regrade plates without touching the shot clock, overlays or render recipe."""

from types import SimpleNamespace

import numpy as np
import pytest

from studio.project import Episode
from studio.renderer import recipe
from studio.look import for_timeline, process


def inputs(bg=128):
    return np.full((144, 81, 3), bg, dtype=np.uint8)


def test_default_pipeline_identity():
    ep = SimpleNamespace(data={}, shots=[SimpleNamespace(id="sun")])
    assert for_timeline(ep) == {"sun": None}
    src = inputs()
    assert process(src, 0, None) is src


def test_voice_cannot_pump_lights_or_move_grain():
    ep = Episode("habakkuk")
    first = for_timeline(ep)["island"]
    src = inputs()
    raw = src.copy()
    a = process(src, 451, first)
    b = process(src, 452, first)
    assert a.shape == src.shape and a.dtype == src.dtype
    assert np.array_equal(src, raw)
    assert abs(a.mean() - b.mean()) < 0.1 and np.any(a != b)
    # Rendering out of order must leave frame identity intact.
    assert np.array_equal(a, process(src, 451, first))
    flat = dict(first, grain=0)
    assert np.array_equal(process(src, 451, flat), process(src, 452, flat))
    assert a[0, 0, 0] < a[72, 40, 0]
    assert process(inputs(255), 0, flat).max() < 255
    assert process(inputs(0), 0, flat).min() > 0


def test_tone_monotonic_and_other_scene_cache_survives():
    ep = Episode("habakkuk")
    curve = for_timeline(ep)["threshold"]
    before = recipe(ep, ep.shots[0], 50, 24)
    ramp = np.broadcast_to(np.arange(256, dtype=np.uint8).reshape(1, -1, 1), (456, 256, 3)).copy()
    res = process(ramp, 0, dict(curve, grain=0, falloff=0))
    assert np.min(np.diff(res[228].astype("i"), axis=0)) >= 0
    ep.data["look"]["base"]["lift"] += 1
    assert for_timeline(ep)["threshold"] != curve
    assert recipe(ep, ep.shots[0], 50, 24) == before


@pytest.mark.parametrize(
    "cfg",
    [
        "wrong",
        {"base": {"sharp": 0.4}},
        {"base": {"falloff": -4}},
        {"base": {"grain": True}},
        {"base": {"bloom": float("nan")}},
        {"base": {}, "shots": {"ocean_typo": {"lift": 0.2}}},
    ],
)
def test_mistakes_fail_during_planning(cfg):
    ep = Episode("habakkuk")
    ep.data["look"] = cfg
    with pytest.raises(ValueError):
        for_timeline(ep)
