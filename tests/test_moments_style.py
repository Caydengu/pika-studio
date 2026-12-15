from copy import deepcopy
import pytest

from studio import events, style
from studio.project import Episode, read, write


def test_each_name_survives_once_on_the_same_frame(tmp_path, monkeypatch):
    ep = Episode("habakkuk", build_root=tmp_path)
    times = events.moments(ep)
    assert len(times) == 30
    assert times[99] == dict(cut=None, events=["ice_word", "crest"])
    assert times[737] == dict(cut="lake", events=["roof"])
    assert times[800] == dict(cut=None, events=["section"])
    assert times[900] == dict(cut=None, events=["duct"])
    calls = []
    monkeypatch.setattr(events, "ff", lambda *args: calls.append(args))
    path = events.windows(ep, tmp_path / "pilot.mp4", 17)
    records = read(path / "index.json")
    assert len(records) == len(calls) == len({r["movie"] for r in records}) == 30
    assert {e: r["frame"] for r in records for e in r["events"]} == ep.data["events"]
    assert {r["cut"]: r["frame"] for r in records if r["cut"]} == {s.id: s.start for s in ep.shots[1:]}
    assert sum(len(r["events"]) + bool(r["cut"]) for r in records) == 45
    assert all(0 <= r["first"] <= r["frame"] < r["stop"] <= ep.total for r in records)


def test_select_active_style_roles(tmp_path, monkeypatch):
    assert style.colour("#aABB9F") == (159, 187, 170)
    for bad in ("#11ffG0", "#FF22  ", "#ABCD", 0):
        with pytest.raises(ValueError, match="RGB"):
            style.colour(bad)
    assert style.role_hashes(False, False) == {}
    full = style.role_hashes(True, True)
    assert full.keys() == {"caption", "label", "measurement"}
    assert style.role_hashes(True, False) == {"caption": full["caption"]}
    settings = deepcopy(style.STYLE)
    settings["label"]["weight"] -= 10
    path = tmp_path / "doc.json"
    write(path, settings)
    monkeypatch.setattr(style, "PATH", path)
    assert style.role_hashes(True, False) == {"caption": full["caption"]}
    with pytest.raises(ValueError, match="Restart"):
        style.role_hashes(False, True)
