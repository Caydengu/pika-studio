"""Offline positive and negative controls on synthetic, decoded BGR frames."""

import json
from fractions import Fraction

import numpy as np
import pytest

from studio.brightness import BrightnessAudit


def gray(level=0, size=(100, 100)):
    return np.full((*size, 3), level, dtype=np.uint8)


def report(frames, cuts=(), fps=24):
    audit = BrightnessAudit(fps, cuts)
    for f in frames:
        audit.push(gray(f) if isinstance(f, int) else f)
    return json.loads(json.dumps(audit.summary(), allow_nan=False))


def test_known_flash_crosses_cut_and_is_timestamped():
    a = report([16, 16, 230, 230, 16], cuts=[2, 4], fps=24)
    assert a["review_count"] == 1
    (event,) = a["events"]
    assert event["scope"] == "global" and event["cuts"] == [2, 4]
    assert event["first"] == dict(frame=2, seconds=0.083333)
    assert event["reversal"] == dict(frame=4, seconds=0.166667)
    assert event["mean_deltas"] == [214, -214]
    assert event["reversing_fraction"] == 1
    assert a["peaks"]["cut_delta"]["frame"] == 2
    assert a["peaks"]["fall"]["frame"] == 4
    assert a["peaks"]["within_shot_delta"]["value"] == 0


def test_patch_reversal_is_localized_without_global_change():
    a = gray(110)
    b = a.copy()
    b[20:30, 60:70] = 210
    b[70:80, 10:20] = 10
    result = report([a, b, a], cuts=[1])
    (e,) = result["events"]
    assert e["scope"] == "localized"
    assert e["mean_deltas"] == [0, 0]
    assert e["reversing_fraction"] == pytest.approx(0.02)
    assert e["largest_patch_fraction"] == pytest.approx(0.01)
    assert e["patch_xyxy"] in ([0.6, 0.2, 0.7, 0.3], [0.1, 0.7, 0.2, 0.8])
    assert result["peaks"]["near_cut_local"]["value"] == pytest.approx(100)


def test_distributed_burst_without_large_connected_patch():
    a = gray(96)
    b = a.copy()
    b[::4, ::4] = 210
    (e,) = report([a, b, a])["events"]
    assert e["largest_patch_fraction"] < 0.006
    assert e["reversing_fraction"] == 0.0625


def test_cadence_and_gap_at_a_fractional_frame_rate():
    a = report([220, 20] * 20, fps=Fraction(24000, 1001))
    assert a["review_count"] == 38  # one per reversing transition, not one per pair
    assert a["densest_second"]["count"] == 24
    assert a["events"][0]["first"]["seconds"] == pytest.approx(0.041708)
    assert report([22] + [180] * 6 + [22])["review_count"] == 1
    assert report([22] + [180] * 7 + [22])["review_count"] == 0


@pytest.mark.parametrize(
    "values", [[100] * 10, list(range(0, 241, 12)), [30, 240, 240, 240], [88, 89, 90, 91, 88, 87]]
)
def test_negative_controls(values):
    result = report(values, cuts=[1])
    assert result["review_count"] == 0 and result["densest_second"] is None
    assert result["cuts"][0]["frame"] == 1


def test_unpaired_local_changes_and_small_glints():
    base = gray(110)
    a = base.copy()
    a[20:35, 20:35] = 210
    b = a.copy()
    b[60:75, 60:75] = 10
    assert report([base, a, b])["review_count"] == 0
    glint = base.copy()
    glint[:7, :7] = 255
    assert report([base, glint, base])["review_count"] == 0


def test_clipping_is_full_resolution_and_independent_from_reversals():
    a = gray(50, (320, 180))
    a[::4, ::4] = 255
    a[1::4, ::4] = [250, 253, 251]
    a[2::4, ::4] = [10, 10, 255]
    result = report([a, a, gray(50, (320, 180))])
    assert result["review_count"] == 0
    assert result["grid_wh"] == [90, 160]
    assert result["peaks"]["any_channel_ceiling_fraction"]["value"] == 0.125
    assert result["peaks"]["full_white_fraction"]["value"] == 0.0625
    assert result["peaks"]["near_white_fraction"]["value"] == 0.125
    (run,) = result["near_white_runs"]
    assert run["first"]["frame"] == 0 and run["last"]["frame"] == 1
    assert run["peak"]["fraction"] == 0.125


def test_reused_buffer_and_isolated_cut_peak():
    frame = gray(20)
    a = BrightnessAudit(24, cuts=[1])
    a.push(frame)
    frame[:] = 51
    a.push(frame)
    frame[:] = 190
    a.push(frame)
    result = a.summary()
    assert result["peaks"]["cut_delta"]["value"] == 31
    assert result["peaks"]["near_cut_delta"]["frame"] == 2
    assert result["peaks"]["near_cut_delta"]["cut"] is False
    assert result["peaks"]["near_cut_local"]["frame"] == 2
    assert result["review_count"] == 0


def test_invalid_input_and_one_frame():
    with pytest.raises(ValueError):
        BrightnessAudit(0)
    with pytest.raises(ValueError):
        BrightnessAudit(24, [0])
    with pytest.raises(ValueError):
        report([])
    with pytest.raises(ValueError):
        report([0, 1], [2])
    with pytest.raises(ValueError):
        report([gray().astype("f")])
    with pytest.raises(ValueError):
        report([gray(), gray(50, (101, 100))])
    a = report([gray(0, (1, 1))])
    assert a["frames"] == 1 and a["events"] == []
