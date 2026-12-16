"""Check the six-angle sound handoff without running the ocean simulation."""

import json
import numpy as np
import pytest
import soundfile as sf

from episodes.habakkuk.art import tracks, tide
from studio.project import digest, read, write


@pytest.fixture
def mix(tmp_path):
    path = tmp_path / "sound"
    path.mkdir()
    plan = read(tracks.EDIT)
    cues, n = tide.cues(plan)
    data = dict(
        cues=cues,
        frames=n // 2000,
        samples=n,
        sample_rate=48000,
        plan=digest(tracks.EDIT),
        sync=tide.action_sync(plan),
        tracks={},
    )
    for name in tracks.TRACKS:
        t = path / (name + ".wav")
        sf.write(t, np.zeros((n, 2)), 48000, subtype="PCM_24" if name == "master" else "FLOAT")
        data["tracks"][name] = {"sha256": digest(t)}
    write(path / "mix.json", data)
    return path


def test_sound_carries_eight_actions_and_six_cuts(mix):
    files = tracks.package(mix)
    csv = files["Cues.csv"].decode().splitlines()
    assert len(csv) == 15
    assert [s.split(",")[4] for s in csv if ",Heel," in s] == ["wing", "ground", "ground", "ground"]
    assert any(s.startswith("141088,2.939333,70.544,Heel,ground,25.544") for s in csv)
    assert "tide.py" in files["Instruments.md"].decode() and b"foley.py" not in files["Instruments.md"]
    assert json.loads(files["Sum.json"])["peak_24bit_steps"] == 0


@pytest.mark.parametrize("field", ["sync", "cues", "plan", "tracks", "sum"])
def test_wrong_plan_or_a_different_track_blocks_the_package(mix, field):
    receipt = read(mix / "mix.json")
    if field == "sync":
        receipt["sync"]["actions"][-1]["sample"] += 1
    elif field == "cues":
        receipt["cues"]["step"][1] += 1 / 24
    elif field == "plan":
        receipt["plan"] = "0" * 64
    else:
        f = mix / "water.wav"
        sf.write(f, np.full((480000, 2), 0.01), 48000, subtype="FLOAT")
        if field == "sum":
            receipt["tracks"]["water"]["sha256"] = digest(f)
    write(mix / "mix.json", receipt)
    with pytest.raises(ValueError):
        tracks.package(mix)


def test_handover_makes_space_only_during_the_walk():
    at, n = tide.cues(read(tracks.EDIT))
    data = {k: np.ones((n, 2)) for k in tracks.TRACKS if k != "master"}
    tide.case_detail(data, at, 0)
    assert all(np.all(a == 1.0) for a in data.values())
    tide.case_detail(data, at, 2.8)
    f = round((at["ground"] + 0.17) * 48000)
    assert 0.7 < data["music"][f, 0] < 0.79 and data["music"][f, 0] < data["engines"][f, 0] < 1
    assert data["droplets_and_steps"][f, 0] > 1.4
    assert (data["water"] == 1).all() and (data["wind"] == 1).all()
    for v in data.values():
        assert (v[: round(2.6 * 48000)] == 1).all() and (v[round(4 * 48000) :] == 1).all()
        assert np.array_equal(v[:, 0], v[:, 1])
        assert np.max(np.abs(np.diff(v[:, 0]))) < 0.001
    for amount in (-1, 6.1, True, None, float("nan")):
        with pytest.raises(ValueError, match="handover"):
            tide.case_detail(data, at, amount)
