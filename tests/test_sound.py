from copy import deepcopy

import numpy as np
import pytest
import soundfile as sf

from studio.project import Episode, digest, read, write
from studio.sound import (
    checked_master,
    levels_for,
    master_bus,
    mix,
    mix_inputs,
    music,
    print_track,
    true_peak,
)
from studio.renderer import recipe


def test_retime_keeps_unaffected_renders_and_moves_music(tmp_path):
    ep = Episode("habakkuk", build_root=tmp_path)
    wall, chart, ice = ep.select("island,gap,ice")
    before = [recipe(ep, sh, 50, 24) for sh in (wall, chart, ice)]
    sounds = deepcopy(mix_inputs(ep))
    ep.data["events"]["turn"] += 3
    after = [recipe(ep, sh, 50, 24) for sh in (wall, chart, ice)]
    assert before[0] == after[0] and before[2] == after[2]
    assert before[1]["beats"]["turn"] + 3 == after[1]["beats"]["turn"]
    assert sounds != mix_inputs(ep)
    ep.data["events"]["turn"] = chart.end
    with pytest.raises(ValueError, match="outside gap"):
        ep.validate()


@pytest.mark.parametrize(
    "cfg",
    [
        {"master": [-26, 6]},
        {"x": [-13, -3]},
        {"../score": [-28, 5]},
        {"fx": [-18]},
        {"x": [float("inf"), 0]},
    ],
)
def test_reject_broken_mix(cfg):
    ep = Episode("habakkuk")
    ep.data["mix"] = cfg
    with pytest.raises(ValueError):
        levels_for(ep)


def test_edition_clock_in_player_and_master(tmp_path):
    ep = Episode("habakkuk", build_root=tmp_path)
    ep.total = ep.fps
    ep.data["events"]["turn"] = 17
    gen = tmp_path / "mock.py"
    gen.write_text("import numpy as np\ndef render(sr,n,at):\n return np.full((n,2),at['turn']/sr)\n")
    first = music(gen, ep)
    assert first.shape == (48000, 2)
    assert first[0, 0] == pytest.approx(17 / 24 / 48000)
    t = np.arange(ep.mix_samples) / ep.sr
    d = np.sin(2 * np.pi * 590 * t) * 0.061
    d[len(d) // 2] = 2
    stems = {"voice": np.column_stack((d, d)), "score": np.column_stack((0.09 * d, 0.13 * d))}
    result = master_bus(stems, ep.sr)
    np.testing.assert_allclose(result, sum(stems.values()), atol=1e-10)
    assert true_peak(result) <= -1.699
    for stem in stems.values():
        assert true_peak(stem) <= -0.349


def test_external_mix_duration_and_channel_count(tmp_path):
    ep = Episode("habakkuk", build_root=tmp_path)
    ep.total = ep.fps
    path = tmp_path / "override.wav"
    for duration, tracks, rate in ((ep.sr, 1, ep.sr), (ep.sr - 1, 2, ep.sr), (ep.sr, 2, 44100)):
        sf.write(path, np.zeros((duration, tracks)), rate)
        with pytest.raises(ValueError, match="full-length"):
            checked_master(ep, path)
    sf.write(path, np.zeros((ep.sr, 2)), ep.sr)
    assert checked_master(ep, path) == path


def test_source_and_delivery_receipt(tmp_path):
    ep = Episode("habakkuk", build_root=tmp_path)
    ep.home = tmp_path / "source"
    ep.total = ep.fps
    ep.data["mix"] = {}
    ep.data.pop("level_rides", None)
    ep.data.pop("transcript", None)
    voice = ep.home / "voice"
    voice.mkdir(parents=True)
    t = np.arange(ep.sr) / ep.sr
    sf.write(voice / "take.flac", 0.1 * np.sin(2 * np.pi * 247 * t), ep.sr)
    write(voice / "edits.json", [[0, 0.82, 0.02]])
    dest = mix(ep)
    assert checked_master(ep) == dest
    receipt = read(dest.with_suffix(".json"))
    assert receipt["hashes"]["master.wav"] == digest(dest)
    write(voice / "edits.json", [[0, 0.82, 0.05]])
    with pytest.raises(ValueError, match="changed"):
        checked_master(ep)
    write(voice / "edits.json", [[0, 0.82, 0.02]])
    sf.write(dest, np.zeros((ep.sr, 2)), ep.sr)
    with pytest.raises(ValueError, match="bytes changed"):
        checked_master(ep)


def test_level_automation_interpolates_in_db():
    from studio.sound import fader, rides_for

    ep = Episode("habakkuk")
    ep.data["events"] = {"folio": 1}
    ep.data["level_rides"] = {"foley": [[0, 0, 0], ["folio", 0, -12]]}
    end = ep.sr // ep.fps
    curve = fader(end + 7, rides_for(ep)["foley"])
    assert list(curve[[0, end // 2, end, end + 6]]) == [0, -6, -12, -12]
    assert fader(30, []) == 0


@pytest.mark.parametrize(
    "rows",
    [
        {"missing": [[0, 0, -3]]},
        {"foley": []},
        {"foley": [[0, 0, -3], [0, 0, 10]]},
        {"foley": [[0, 0, float("nan")]]},
        {"foley": [[0, -1, 0]]},
        {"foley": [["unwritten", 0, 0]]},
        {"foley": [[0, 1]]},
        {"foley": [[0, 1, 1], [0, 0, 0]]},
        {"foley": [[0, 1000, 0]]},
    ],
)
def test_invalid_rides(rows):
    from studio.sound import rides_for

    ep = Episode("habakkuk")
    ep.data["level_rides"] = rows
    with pytest.raises(ValueError):
        rides_for(ep)


def test_voice_automation_changes_monitor_without_recutting_take(tmp_path):
    # Uncompressed dialogue stays available for a real mix session. A ride
    # changes a phrase on that stem, never the input performance or clock.
    ep = Episode("habakkuk", build_root=tmp_path)
    ep.home = tmp_path / "source"
    ep.total = ep.fps
    ep.data["mix"] = {}
    ep.data.pop("transcript", None)
    voice = ep.home / "voice"
    voice.mkdir(parents=True)
    t = np.arange(ep.sr) / ep.sr
    sf.write(voice / "take.flac", 0.06 * np.sin(2 * np.pi * 268 * t), ep.sr)
    write(voice / "edits.json", [[0, 0.96, 0.02]])
    original = digest(voice / "take.flac")
    ep.data["events"] = {"line": 12}
    ep.data["level_rides"] = {"dialogue": [[0, 0, 0], ["line", -0.12, 0], ["line", 0.12, -5.2]]}
    file = mix(ep)
    pair, sr = sf.read(file.parent / "dialogue.wav")
    assert pair.shape == (sr, 2)
    assert np.array_equal(pair[:, 0], pair[:, 1])
    ratio = np.linalg.norm(pair[7 * sr // 10 : 9 * sr // 10]) / np.linalg.norm(
        pair[sr // 5 : 2 * sr // 5]
    )
    assert 20 * np.log10(ratio) == pytest.approx(-5.2, abs=0.05)
    assert digest(voice / "take.flac") == original
    assert checked_master(ep) == file
    ep.data["level_rides"]["dialogue"][2][2] = -3.0
    with pytest.raises(ValueError, match="changed"):
        checked_master(ep)


def test_float_prints_store_samples_without_a_clock(tmp_path):
    x = np.array([[0.00123, -0.5], [0.81, -0.0034], [0.0, 1.00003]], float)
    a, b = tmp_path / "a.wav", tmp_path / "b.wav"
    print_track(a, x, 48000)
    print_track(b, x, 48000)
    assert digest(a) == digest(b)
    assert b"PEAK" not in a.read_bytes().split(b"data", 1)[0]
    y, sr = sf.read(a)
    assert sr == 48000 and sf.info(a).subtype == "FLOAT"
    np.testing.assert_array_equal(x.astype(np.float32), y)
    print_track(b, x * 0.95, 48000, master=True)
    assert sf.info(b).subtype == "PCM_24"


@pytest.mark.parametrize("hold", [26, 29, 35, 41, 65])
def test_lake_air_ends_in_order_after_an_earlier_dive(hold):
    from episodes.habakkuk.edit.foley import roof_wind

    lake = 949 / 24
    duration, curve = roof_wind(lake, (949 + hold) / 24)
    assert duration == pytest.approx(hold / 24 + 0.15)
    assert curve[0] == (0, 0) and curve[-1] == (duration, 0)
    times = [p[0] for p in curve]
    assert np.min(np.diff(times)) >= 0.179
    if hold >= 41:
        assert curve[1:3] == [(0.3, 0.19), (1.6, 0.14)]
    with pytest.raises(ValueError, match="creak"):
        roof_wind(0, 25 / 24)
