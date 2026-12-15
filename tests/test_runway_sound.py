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
