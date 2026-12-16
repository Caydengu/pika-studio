"""Count changes that the viewer sees, independent of render file boundaries."""

import json
from types import SimpleNamespace

import pytest

from studio import pacing
from studio.project import Episode, write


def test_final_timing_and_continuous_moves(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["studio.pacing", "--episode", "habakkuk@breath"])
    pacing.main()
    result = json.loads(capsys.readouterr().out)
    assert result["fps"] == 24 and result["warnings"] == []
    assert result["summary"] == dict(
        source_clips=19,
        distinct_shots=18,
        shortest_frames=39,
        shortest_seconds=1.625,
        preferred_1_5_to_3s=12,
        under_1s=0,
    )
    shots = result["shots"]
    assert [s["frames"] for s in shots[:4]] == [54, 67, 64, 54]
    assert [(s["clips"], s["start"], s["end"]) for s in shots if len(s["clips"]) > 1] == [
        (["long", "afterspan"], 546, 700),
        (["wreck", "linger"], 1309, 1440),
    ]
    assert sum(s["frames"] for s in shots) == Episode("habakkuk@breath").total


@pytest.fixture
def film(tmp_path):
    ep = SimpleNamespace(home=tmp_path, fps=30, name="test", variant=None, shots=[])
    start = 0
    for clip, length in zip("abcde", [29, 30, 45, 90, 91], strict=True):
        ep.shots.append(SimpleNamespace(id=clip, start=start, end=start + length))
        start += length
    return ep


def test_editorial_bounds_and_chained_moves(film):
    result = pacing.report(film)
    assert [s["preferred"] for s in result["shots"]] == [False, False, True, True, False]
    assert result["summary"]["under_1s"] == 1
    assert len(result["warnings"]) == 1 and "Frame 0 (a)" in result["warnings"][0]
    write(film.home / "edit/pacing.json", {"continuations": [["a", "b"], ["b", "c"]]})
    joined = pacing.report(film)
    assert joined["warnings"] == []
    assert joined["shots"][0]["clips"] == ["a", "b", "c"]
    assert joined["shots"][0]["frames"] == 104


@pytest.mark.parametrize(
    "rules",
    [
        {},
        {"continuations": "ab"},
        {"continuations": [["a"]]},
        {"continuations": [["a", []]]},
        {"continuations": [["a", "c"]]},
        {"continuations": [["b", "a"]]},
        {"continuations": [["a", "b"], ["a", "b"]]},
    ],
)
def test_malformed_or_stale_rules(film, rules):
    write(film.home / "edit/pacing.json", rules)
    with pytest.raises(ValueError):
        pacing.report(film)


@pytest.mark.parametrize(
    "name,frame",
    [
        ("habakkuk", 525),
        ("habakkuk@breath", 487),
        ("habakkuk@short", 396),
        ("habakkuk@feature", 455),
    ],
)
def test_camera_switch_inside_clip_survives_trim(name, frame):
    ep = Episode(name)
    cuts = pacing.camera_cuts(ep)
    assert cuts == {frame: "macro"}
    assert ep.data["events"]["macro"] == frame
    s = ep.select("pulp")[0]
    assert ep.local(s, frame) == 60
    views = pacing.report(ep)["shots"]
    assert [v["clips"] for v in views if v["start"] == frame or v["end"] == frame] == [
        ["pulp"],
        ["pulp"],
    ]
    assert sum(v["frames"] for v in views) == ep.total


def test_only_retained_camera_changes_are_counted(tmp_path):
    ep = Episode("habakkuk@short")
    src, offset = ep.take(ep.select("pulp")[0])
    # End or start exactly on a change, and the switch is no longer interior.
    ep._takes["pulp"] = (src, 59)
    assert pacing.camera_cuts(ep) == {}
    ep._takes["pulp"] = (src, offset)
    ep.data["events"]["macro"] += 1
    with pytest.raises(ValueError, match="camera"):
        pacing.camera_cuts(ep)


@pytest.mark.parametrize(
    "value",
    [
        {},
        {"cuts": "bad"},
        {"cuts": [{}]},
        {"cuts": [{"clip": "pulp", "local_frame": True, "event": "macro"}]},
        {"cuts": [{"clip": "pulp", "local_frame": 1, "event": "macro"}]},
        {"cuts": [{"clip": "pulp", "local_frame": 61, "event": "macro"}]},
        {"cuts": [{"clip": "pulp", "local_frame": 60, "event": "typo"}]},
        {"cuts": [{"clip": "typo", "local_frame": 60, "event": "macro"}]},
        {"cuts": [{"clip": "pulp", "local_frame": 60, "event": "macro"}] * 2},
    ],
)
def test_reject_changed_camera_cut_metadata(tmp_path, value):
    ep = Episode("habakkuk")
    ep.home = tmp_path
    write(ep.home / "edit/camera_cuts.json", value)
    with pytest.raises(ValueError, match="camera"):
        pacing.report(ep)
