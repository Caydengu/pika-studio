"""Offline controls for the advisory phone-size motion report."""

from itertools import pairwise
import json
from types import SimpleNamespace

import numpy as np
import pytest

from studio.motion_audit import MotionAudit


def picture(level):
    return np.full((224, 126, 3), level, np.uint8)


def episode(total, cuts=(), events=None):
    bounds = [0, *cuts, total]
    return SimpleNamespace(
        total=total,
        fps=24,
        data={"events": events or {}},
        shots=[SimpleNamespace(id=f"s{i}", start=a, end=b) for i, (a, b) in enumerate(pairwise(bounds))],
    )


def report(frames, **kwargs):
    audit = MotionAudit(episode(len(frames), **kwargs))
    for f in frames:
        audit.push(picture(f) if isinstance(f, int) else f)
    result = audit.summary()
    assert audit.summary() == result
    return json.loads(json.dumps(result, allow_nan=False))


def test_authored_recall_and_internal_macro_are_ranked_but_do_not_raise_reviews():
    # The last shot recalls the first. An internal camera switch belongs to the second shot.
    frames = [20, 25, 30, 230, 225, 220, 80, 82, 84, 20, 25, 30]
    r = report(frames, cuts=[3, 9], events={"macro": 6})
    assert r["advisory"] and r["review_count"] == 0
    assert [(c["frame"], c["rank"], c["mark"]) for c in r["authored_cuts"]] == [
        (3, 1, "s1"),
        (6, 2, "macro"),
        (9, 3, "s2"),
    ]
    assert r["shots"][1]["peak"] == dict(frame=4, seconds=0.166667, change=5, rank=6)
    assert r["shots"][1]["mean_by_second"] == [3.5]


def test_single_frame_foreign_insert_with_identical_mean_brightness():
    base = picture(100)
    noise = np.random.default_rng(4).choice([0, 200], size=(224, 126, 3)).astype(np.uint8)
    noise[:, 63:] = 200 - noise[:, :63]
    assert noise.mean() == base.mean()
    r = report([base] * 4 + [noise] + [base] * 5)
    assert r["review_count"] == 1 and r["unexpected_cuts"] == []
    (pop,) = r["pops"]
    assert pop["frame"] == 4 and pop["rank"] == 1
    assert pop["across_change"] == 0
    assert pop["change"] == pop["exit_change"] == 100
    assert r["shots"][0]["review_counts"]["pops"] == 1


def test_local_one_frame_pop_and_excluded_interface_regions():
    patch = picture(36)
    patch[88:100, 44:56] = 220
    r = report([36, patch, 36])
    assert r["pops"][0]["local_reversal"] == 184
    assert r["pops"][0]["change"] < 3
    overlays = picture(36)
    overlays[16:36] = overlays[146:179] = overlays[:, 111:] = 255
    r = report([36, overlays, 36])
    assert r["review_count"] == 0 and r["shots"][0]["peak"]["change"] == 0


def test_surprise_cut_is_time_stamped_even_on_a_sound_mark():
    r = report([25, 27, 29, 31, 151, 153, 155], events={"strike": 4})
    assert r["review_count"] == 1
    assert r["unexpected_cuts"] == [
        dict(
            shot="s0",
            frame=4,
            seconds=0.166667,
            change=120,
            rank=1,
            baseline=2,
            changed_fraction=1,
        )
    ]


def test_slow_and_short_holds_do_not_join_across_an_edit():
    assert report([40] * 11, cuts=[6])["review_count"] == 0
    assert report([40] * 20, cuts=[10])["review_count"] == 0
    r = report([20, 25] + [30, 31] * 6 + [40, 45])
    assert r["quiet_holds"] == [dict(shot="s0", start=2, end=14, seconds=0.5, mean_change=1)]
    assert r["review_count"] == 1


def test_continuous_movement_even_with_a_quiet_background():
    frames = []
    for i in range(48):
        f = picture(30)
        f[80:90, 10 + i : 20 + i] = 220
        frames.append(f)
    r = report(frames)
    assert r["review_count"] == 0
    a, b = r["shots"][0]["mean_by_second"]
    assert 0 < a == b < 1


def test_truncated_review_list_keeps_total_and_orders_strongest_first():
    frames = []
    for value in range(60, 130, 10):
        frames.extend([20] * 8 + [value])
    r = report(frames + [20] * 8)
    assert r["review_count"] == r["review_counts"]["pops"] == 7
    assert [x["change"] for x in r["pops"]] == [100, 90, 80, 70, 60]


def test_one_frame_shot_and_read_only_reused_input():
    audit = MotionAudit(episode(3, cuts=[1]))
    f = picture(100)
    f.setflags(write=False)
    audit.push(f)
    f.setflags(write=True)
    f[:] = 140
    audit.push(f)
    audit.push(f)
    r = audit.summary()
    assert r["authored_cuts"][0]["change"] == 40
    assert r["shots"][0]["peak"] is None and r["shots"][0]["mean_by_second"] == [None]


def test_rejects_wrong_size_dtype_and_coverage():
    audit = MotionAudit(episode(1))
    with pytest.raises(ValueError, match="Incomplete"):
        audit.summary()
    for bad in (picture(0)[::2], picture(0).astype(float)):
        with pytest.raises(ValueError, match="BGR"):
            audit.push(bad)
    audit.push(picture(10))
    with pytest.raises(ValueError, match="More frames"):
        audit.push(picture(10))
