"""A picture board is an observation. It may not repair, select or approve a take."""

import json
from hashlib import sha256
import base64

import pytest
from PIL import Image

from studio import board, frame_manifest, renderer
from studio.project import Episode, digest, read, write
from test_provenance import ep as ep, plates


def test_bad_samples_hold_their_own_places(ep, tmp_path):
    plates(ep, 50, 24)
    early = renderer.folder(ep, ep.shots[0], 50, 24)
    late = renderer.folder(ep, ep.shots[1], 50, 24)
    bad = early / "0008.projection.json"
    row = read(bad)
    row["points"]["a"][1] += 0.035
    write(bad, row)
    (late / "0001.png").unlink()
    Image.new("RGB", ep.size(50), "green").save(late / "0008.png")

    def files():
        return {str(p): digest(p) for p in ep.path("frames").rglob("*") if p.is_file()}

    before = files()
    out = tmp_path / "result.html"
    snap = board.run(ep, out, scale=50, samples=24, compare=(100, None), audio=True)
    assert files() == before
    rows = snap["cards"]
    assert [p["state"] for p in rows[0]["takes"][0]["pictures"]] == ["approved", "check", "approved"]
    assert [p["state"] for p in rows[1]["takes"][0]["pictures"]] == ["missing", "approved", "check"]
    assert all(p["state"] == "approved" for r in rows for p in r["takes"][1]["pictures"])
    assert [p["frame"] for p in rows[1]["takes"][1]["pictures"]] == [16, 19, 23]
    sound = snap["audio"]
    assert digest(ep.path("audio/master.wav")) == sound["wav"]
    assert sha256(base64.b64decode(sound["mp3"])).hexdigest() == sound["sha256"]
    text = out.read_text()
    payload = json.loads(text.split('id="plan">', 1)[1].split("</script>", 1)[0])
    assert payload["cards"] == rows
    assert all(
        ("preview" in p) == (p["state"] == "approved")
        for r in rows
        for t in r["takes"]
        for p in t["pictures"]
    )
    with pytest.raises(ValueError, match="new HTML"):
        board.run(ep, out)


def test_unindexed_stale_recipe_and_no_renders(ep):
    a, b = ep.shots
    stage = renderer.folder(ep, a, 100)
    (stage / frame_manifest.NAME).unlink()
    assert {p["state"] for p in board.inspect(ep, a, 100, None)["pictures"]} == {"unindexed"}
    write(stage / "recipe.json", {"size": [200, 100]})
    assert {p["state"] for p in board.inspect(ep, a, 100, None)["pictures"]} == {"check"}
    assert {p["state"] for p in board.inspect(ep, b, 50, 24)["pictures"]} == {"missing"}
    with pytest.raises(ValueError, match="distinct"):
        board.snapshot(ep, scale=100, samples=None, compare=(100, None))
    with pytest.raises(ValueError, match="source and frame"):
        board.run(ep, ep.path("frames/not-a-frame.html"))


def test_wrong_master_and_input_aliases(ep, tmp_path):
    a = ep.shots[0]
    old = renderer.folder(ep, a, 100) / "0001.png"
    path = tmp_path / "other.png"
    old.rename(path)
    old.symlink_to(path)
    assert board.inspect(ep, a, 100, None)["pictures"][0] == {"local": 1, "frame": 0, "state": "check"}
    meta = ep.path("audio/master.json")
    write(meta, {"hashes": {}})
    with pytest.raises(ValueError, match="mix"):
        board.snapshot(ep, audio=True)
    assert board.snapshot(ep, audio=False)["audio"] is None


def test_trimmed_camera_clocks_without_cache(tmp_path):
    e = Episode("habakkuk@feature", build_root=tmp_path.resolve())
    data = board.snapshot(e)
    insert = next(r for r in data["cards"] if r["id"] == "brooklyn")
    assert [(p["frame"], p["local"]) for p in insert["takes"][0]["pictures"]] == [
        (118, 4),
        (139, 25),
        (160, 46),
    ]
    assert insert["credit"] and insert["note"] and len(insert["sources"]) >= 2
    assert not list(tmp_path.iterdir())
    data["title"] = "</script><button>hello</button>@@OFL@@"
    assert data["title"] not in board.page(data)
