"""The first picture of a different evidentiary status should say so."""

import cv2
import numpy as np
import pytest
from studio.graphics import context_label, label_schedule
from studio.project import Episode


@pytest.mark.parametrize("version", [None, "wide"])
def test_changing_look_preserves_context(version):
    ep = Episode("habakkuk", version)
    assert label_schedule(ep) == [
        (0, 121, "Proposal in 3D"),
        (584, 698, "Proposal in 3D"),
        (698, 800, "Reconstruction"),
        (800, 978, "Illustrative cutaway"),
        (978, 1030, "Reconstruction"),
        (1188, 1368, "Reconstruction"),
    ]


@pytest.mark.parametrize(
    "change", ["missing", "wrong", "straddle", "late", "short", "duplicate", "typo", "bad-type"]
)
def test_no_unmarked_transition_or_mistaken_image_source(change):
    ep = Episode("habakkuk")
    cues = ep.data["editorial_labels"]
    if change == "missing":
        cues.pop(2)
    if change == "wrong":
        cues[2]["text"] = "Proposal in 3D"
    if change == "straddle":
        cues[1]["stop"] = ep.data["events"]["roof_top"] + 1
        cues[2]["first"] = cues[1]["stop"]
    if change == "late":
        cues[2]["first"] = "roof"
    if change == "short":
        cues[1]["stop"] = ep.data["events"]["runway"] + ep.fps - 1
    if change == "duplicate":
        ep.data["context_rules"]["reconstruction"] = "Proposal in 3D"
    if change == "typo":
        ep.data["context_rules"]["recon"] = "R"
    if change == "bad-type":
        ep.data["context_rules"]["proposal"] = []
    with pytest.raises(ValueError):
        ep.validate()


def test_optional_for_an_episode_without_context_labels():
    ep = Episode("habakkuk")
    ep.data.pop("context_rules")
    ep.data.pop("editorial_labels")
    ep.validate()
    assert label_schedule(ep) == []


def test_cutaway_stays_identified_at_both_scales():
    ep = Episode("habakkuk")
    marks = ep.data["events"]
    windows = label_schedule(ep)
    for frame in (marks["section"], marks["cooling"], marks["duct"], marks["summer"] - 1):
        assert [t for first, stop, t in windows if first <= frame < stop] == ["Illustrative cutaway"]
    for frame in (marks["section"] - 1, marks["summer"]):
        assert [t for first, stop, t in windows if first <= frame < stop] == ["Reconstruction"]


@pytest.mark.parametrize("width", [540, 1080, 2160])
@pytest.mark.parametrize(
    "label", ["Proposal in 3D", "Illustrative cutaway", "Reconstruction", "1942 convoy photo"]
)
def test_local_shadow_fades_away_and_survives_reduction(width, label):
    x, y, transmittance, tint = context_label(label, width, round(width * 16 / 9))
    assert x > 0 and y > 0
    assert np.isfinite(tint).all() and 0 <= transmittance.min() <= transmittance.max() <= 1
    # Check the shadow over pale sky. A straight visible boundary at the
    # edge of the little compositor tile would look like a rectangle.
    tile = 255 * transmittance + tint
    assert np.min(tile[[0, -1]]) > 252 and np.min(tile[:, [0, -1]]) > 252
    tiny = cv2.resize(
        tile,
        (round(270 * tile.shape[1] / width), round(270 * tile.shape[0] / width)),
        interpolation=cv2.INTER_AREA,
    )
    assert np.count_nonzero(tiny.mean(axis=2) < 144) > 360
    # At a 270-pixel phone width, the stronger shadow has some genuinely
    # dark pixels even on white. With the old halo the count was zero.
    assert np.count_nonzero(tiny.mean(axis=2) < 56) > 95
    # The same letters must supply bright pixels over black water.
    assert np.count_nonzero(tint.mean(axis=2) > 214) > (width / 1080) ** 2 * 1850
