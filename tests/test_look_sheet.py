"""Blind comparisons must keep the treatment and source key out of the cards."""

import shutil

import cv2
import numpy as np
import pytest

from studio import look_sheet as proof, renderer
from studio.project import digest, read
from test_provenance import ep as ep


def test_replay_seeded_controls_and_key(ep, tmp_path):
    dest = tmp_path / "set"
    frames = ["two:5:0.5:0.95", "one:9", "two:7"]
    cards = proof.run(ep, frames, dest, scale=100, same=2, pair=3)
    paths = sorted(cards.iterdir())
    assert [p.name for p in paths] == ["01.png", "02.png", "03.png"]
    a, b, c = read(dest / "key.json")["cards"]
    assert a["order"] == [2, 0, 1]
    assert a["frame"] == 20 and a["source"]["local"] == 5 and a["source"]["index"] == "approved"
    assert a["settings"][0] is None
    assert a["sha256"] == digest(paths[0])
    assert b["order"] == [0, 0, 0] and c["order"] == [2, 0, 2]
    for i in [1, 2]:
        pix = cv2.imread(str(paths[i]))
        left, mid, right = np.split(pix, 3, axis=1)
        assert np.array_equal(left, right)
        assert np.array_equal(left, mid) == (i == 1)
    other = proof.run(ep, frames, tmp_path / "other", scale=100, same=2, pair=3)
    assert [digest(p) for p in paths] == [digest(p) for p in sorted(other.iterdir())]
    with pytest.raises(ValueError, match="unused"):
        proof.run(ep, frames, dest, scale=100)


@pytest.mark.parametrize(
    "address", ["one:0", "all:5", "one:17", "one:4:1.1:0.5", "one:4:0:NaN", "two:1:0.2", "one,two:1"]
)
def test_validate_address(ep, address):
    with pytest.raises(ValueError):
        proof.point(ep, address)


@pytest.mark.parametrize("same,pair", [(1, 1), (2, None), (0, None)])
def test_control_positions(ep, tmp_path, same, pair):
    with pytest.raises(ValueError, match="control"):
        proof.run(ep, ["two:1"], tmp_path / "set", same=same, pair=pair)


def test_reject_drift_before_publishing(ep, tmp_path):
    stage = renderer.folder(ep, ep.shots[1], 100)
    shutil.copyfile(stage / "0002.png", stage / "0001.png")
    out = tmp_path / "dest"
    with pytest.raises(ValueError, match="indexed"):
        proof.run(ep, ["one:7", "two:1"], out, scale=100)
    assert not out.exists()
    with pytest.raises(ValueError, match="outside"):
        proof.run(ep, ["one:7"], stage / "test", scale=100)


def test_parameters_and_edge_detail():
    for i in [0, 1, 2]:
        settings = {key: k[i] for key, k in proof.PARAMETERS.items()}
        for test in proof.treatments(settings):
            assert test.keys() == settings.keys()
            for k, v in test.items():
                low, _, high = proof.PARAMETERS[k]
                assert low <= v <= high
    frame = np.random.default_rng(12).integers(256, size=(400, 340, 3), dtype=np.uint8)
    for xy in ((0.0, 0.0), (1.0, 1.0)):
        sheet = proof.card(frame, 36, proof.treatments(None), [0, 0, 0], xy)
        actual = sheet[-186:, :324]
        expected = frame[-186:, -324:] if xy[0] else frame[:186, :324]
        assert np.array_equal(actual, expected)
