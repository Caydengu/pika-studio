"""The same camera has a different clock after a trim."""

import json
import re
import pytest

from studio import frame_guide as guide
from studio.archive import motion_notes
from studio.project import Episode

ALSO = ["habakkuk@feature", "habakkuk@short"]


def test_clock_crosses_every_cut_and_returns_the_camera_number(tmp_path):
    ep = Episode("habakkuk")
    out = guide.export(ep, ALSO, "Habakkuk", tmp_path / "frames.html")
    raw = out.read_text()
    cuts = json.loads(re.search(r'id="catalogue" type="application/json">(.*?)</script>', raw)[1])
    assert len(cuts) == 3
    for e, data in zip(guide.editions(ep, ALSO), cuts, strict=True):
        first = 0
        for shot, r in zip(e.shots, data["shots"], strict=True):
            assert first == r["first"] and r["last"] == shot.end - 1
            assert r["last"] - first == r["take_out"] - r["take_in"]
            assert r["package"].startswith("Habakkuk-")
            for n in range(shot.start, shot.end):
                assert r["take_in"] + n - first == e.local(shot, n)
            first = r["last"] + 1
        assert first == data["frames"] == e.total
    photo, roof = cuts[1]["shots"][2], cuts[1]["shots"][9]
    assert (photo["scene"], photo["first"], photo["take_in"]) == ("pickup-brooklyn.blend", 118, 4)
    assert (roof["scene"], roof["first"], roof["take_in"]) == ("08-match.blend", 668, 1)
    assert cuts[2]["shots"][0]["scene"] == "threshold/threshold.blend"
    assert cuts[2]["shots"][0]["take_in"] == 9
    assert str(tmp_path) not in raw
    with pytest.raises(ValueError, match="new HTML"):
        guide.export(ep, ALSO, "Habakkuk", out)


def test_scene_guide_labels_the_source_clock():
    ep = Episode("habakkuk")
    note = motion_notes(ep, ep.select("convoy")[0], "convoy.blend", ALSO).decode()
    assert "57.00-second source cut only" in note
    assert "161–206 | 7–52" in note
    assert "97–148 | 2–53" in note
    extra = guide.table(ep, ALSO, {"afterspan"})
    assert "628–667 | 115–154" in extra and "habakkuk@short" not in extra
    assert "Timeline.json" in guide.table(ep, [], {"convoy"})


def test_unknown_or_duplicate_edits_and_alias():
    ep = Episode("habakkuk")
    with pytest.raises(ValueError, match="Duplicate"):
        guide.editions(ep, ALSO * 2)
    with pytest.raises(ValueError, match="this source"):
        guide.editions(ep, ["greenwich"])
    with pytest.raises(ValueError, match="prefix"):
        guide.catalogue(ep, [], "../elsewhere")
    with pytest.raises(ValueError, match="source episode"):
        guide.editions(Episode(ALSO[0]))
