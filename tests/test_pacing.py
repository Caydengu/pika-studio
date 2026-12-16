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
        distinct_shots=17,
        shortest_frames=39,
        shortest_seconds=1.625,
        preferred_1_5_to_3s=10,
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
