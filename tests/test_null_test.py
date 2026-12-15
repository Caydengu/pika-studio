"""Reopening the actual sound ZIP catches routing mistakes that survive a hash check."""

from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

from studio import archive, null_test, sound
from studio.project import Episode, digest, write


def _session(tmp_path, *, pan_error=0.0):
    ep = Episode("greenwich", build_root=tmp_path / "local")
    ep.total = 4
    out = ep.path("audio")
    out.mkdir(parents=True)
    meta = {"inputs": sound.mix_inputs(ep), "hashes": {}}
    n = ep.mix_samples
    voice = np.zeros((n, 2))
    voice[10] = 0.25
    other = np.zeros_like(voice)
    other[99] = [0.125, -0.125]
    master = voice + other
    master[10, 1] += pan_error
    for key, buf in (("dialogue.wav", voice), ("foley.wav", other), ("master.wav", master)):
        sound.print_track(out / key, buf, ep.sr, master=key == "master.wav")
        meta["hashes"][key] = digest(out / key)
    write(out / "master.json", meta)
    package = archive.publish(tmp_path / "sound.zip", archive.stems(ep))
    return ep, package


def test_stereo_unity_and_editor_export(tmp_path):
    ep, path = _session(tmp_path)
    report = null_test.compare(ep, path, bounce=ep.path("audio", "master.wav"), compare_build=True)
    assert report["byte_match"] and report["within_rounding_bound"]
    assert report["sum_minus_master"]["peak_position"] is None
    assert report["export_minus_master"]["peak_dbfs"] is None
    assert report["rounding_bound_24bit_steps"] == 1.5
    assert report["sample_rate"] == ep.sr and report["archive_sha256"] == digest(path)
    flat = tmp_path / "flat.wav"
    a = sf.read(ep.path("audio", "master.wav"))[0]
    a[200, 1] = -0.5
    sf.write(flat, a, ep.sr, subtype="PCM_24")
    r = null_test.compare(ep, path, bounce=flat)
    assert r["export_minus_master"]["differing_channel_samples"] == 1
    assert r["export_minus_master"]["peak_position"] == dict(
        sample=200, seconds=200 / ep.sr, channel="R"
    )
    assert r["within_rounding_bound"] and "rebuild" not in r


def test_wrong_route_detected_with_valid_archive_receipts(tmp_path):
    ep, path = _session(tmp_path, pan_error=0.125)
    report = null_test.compare(ep, path)
    assert report["sum_minus_master"]["peak_position"]["sample"] == 10
    assert not report["within_rounding_bound"]
    assert report["sum_minus_master"]["peak_24bit_steps"] == 2**20


def test_distinguish_changed_build_from_damaged_local_track(tmp_path):
    ep, path = _session(tmp_path)
    local = ep.path("audio", "foley.wav")
    a, sr = sf.read(local)
    a[0, 0] = 0.25
    sound.print_track(local, a, sr)
    with pytest.raises(ValueError, match="changed"):
        null_test.compare(ep, path, compare_build=True)
    import json

    receipt = local.with_name("master.json")
    meta = json.loads(receipt.read_text())
    meta["hashes"][local.name] = digest(local)
    write(receipt, meta)
    r = null_test.compare(ep, path, compare_build=True)
    assert r["within_rounding_bound"] and not r["byte_match"]
    assert r["rebuild"]["foley.wav"]["differing_channel_samples"] == 1
    assert r["rebuild"]["master.wav"]["differing_channel_samples"] == 0


@pytest.mark.parametrize("layout", ["mono", "short", "late", "format", "nan", "flac"])
def test_wrong_clock_or_malformed_signal(tmp_path, layout):
    p = tmp_path / "unknown.wav"
    ep = SimpleNamespace(sr=48000, mix_samples=20)
    data = np.zeros((19 if layout == "short" else 20, 1 if layout == "mono" else 2))
    if layout == "nan":
        data[1, 0] = np.nan
    fmt = "FLAC" if layout == "flac" else "WAV"
    sf.write(
        p,
        data,
        44100 if layout == "late" else 48000,
        subtype="PCM_24" if layout in {"flac", "format"} else "FLOAT",
        format=fmt,
    )
    with pytest.raises(ValueError):
        null_test._decode(p, ep, "Export", "FLOAT")


def test_different_episode_and_stale_archive(tmp_path):
    ep, path = _session(tmp_path)
    ep.total += 1
    with pytest.raises(ValueError, match="earlier or different"):
        null_test.compare(ep, path)
