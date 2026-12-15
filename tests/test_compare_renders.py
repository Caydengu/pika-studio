"""Small, separately rendered frame sets on independent recipe hashes."""

import shutil

from PIL import Image
import pytest

from studio import compare_renders as review
from studio import frame_manifest, renderer
from studio.project import read, write
from test_provenance import ep as ep, plates


@pytest.fixture
def pair(ep):
    plates(ep, scale=50, samples=24)
    return ep


def compare(pair, name="one", **kw):
    return review.compare(pair, pair.select(name)[0], scale=100, **kw)


def test_contacts_use_full_episode_order_and_match_each_local_clock(pair, tmp_path):
    pair.data["title"] = "<view/>"
    root = tmp_path / "compare"
    output = review.run(pair, "two,one", root, scale=100)
    html = output.read_text()
    assert "<view/>" not in html and "&lt;view/&gt;" in html
    assert html.index("SHOT 02") < html.index("SHOT 01")
    assert html.count("data:image/jpeg;base64,") == 8
    a, b = read(root / "comparison.json")["shots"]
    assert a["first"] == 16 and b["first"] == 0
    assert a["inspect"] == [] and b["inspect"] == []
    for r in [a, b]:
        assert r["mean"] == r["peak"] == 0
        assert r["worst"] == 1 and len(r["metrics"]) == r["frames"]
        assert r["final"]["recipe"] != r["proof"]["recipe"]
        assert r["final"]["frames"][0]["index"] == "approved"
        assert not r["final"]["frames"][0]["timed"]
    with pytest.raises(ValueError, match="unused"):
        review.run(pair, "two", root, scale=100)


def test_changed_file_and_stale_stage(pair):
    shot = pair.shots[1]
    target = renderer.folder(pair, shot, 100)
    a = target / "0002.png"
    shutil.copyfile(target / "0001.png", a)
    with pytest.raises(ValueError, match="indexed"):
        compare(pair, "two")
    (target / frame_manifest.NAME).unlink()
    report = compare(pair, "two")
    assert report["inspect"] == [2] and report["metrics"][1]["repeat"]
    assert report["metrics"][1]["neighbour"] == -1
    assert report["final"]["frames"][1]["index"] == "unindexed"
    assert not (target / frame_manifest.NAME).exists()
    (target / "timing.jsonl").write_text('{"frame":2,"seconds":0.15,"bytes":80}\n')
    with pytest.raises(ValueError, match="Byte count"):
        compare(pair, "two")


def test_read_both_projection_and_picture(pair):
    stage = renderer.folder(pair, pair.shots[0], 50, 24)
    side = stage / "0009.projection.json"
    original = read(side)
    original["points"]["b"][0] += 0.02
    write(side, original)
    with pytest.raises(ValueError, match="indexed"):
        compare(pair)
    (stage / frame_manifest.NAME).unlink()
    report = compare(pair)
    assert report["inspect"] == [9]
    assert report["metrics"][8]["projection_px"] == pytest.approx(2.16)
    assert not report["metrics"][8]["neighbour"]
    original["frame"] = 8
    write(side, original)
    with pytest.raises(ValueError, match="projection"):
        compare(pair)


def test_later_frame_matches_next_rehearsal_and_images_are_rechecked(pair):
    stage = renderer.folder(pair, pair.shots[1], 100)
    (stage / frame_manifest.NAME).unlink()
    shutil.copyfile(stage / "0006.png", stage / "0005.png")
    report = compare(pair, "two")
    assert report["inspect"] == [5, 6]
    assert report["metrics"][4]["neighbour"] == 1
    assert report["metrics"][5]["neighbour"] == 0
    Image.new("RGB", pair.size(100)).save(stage / "0005.png")
    with pytest.raises(ValueError, match="during review"):
        review.comparison_still(pair, "two", report["final"], 5)


def test_no_in_place_or_identical_comparison(pair, tmp_path):
    with pytest.raises(ValueError, match="independently"):
        compare(pair, proof_scale=100, proof_samples=None)
    with pytest.raises(ValueError, match="once"):
        review.run(pair, "one,one", tmp_path / "dup", scale=100)
    with pytest.raises(ValueError, match="outside"):
        review.run(pair, "one", pair.path("frames", "bad"), scale=100)
    with pytest.raises(ValueError, match="positive"):
        compare(pair, proof_samples=-1)


def test_report_rejects_wrong_or_moved_picture(pair, tmp_path):
    stage = renderer.folder(pair, pair.shots[1], 50, 24)
    img = stage / "0004.png"
    other = tmp_path / "store.png"
    img.rename(other)
    img.symlink_to(other)
    with pytest.raises(ValueError, match="original"):
        compare(pair, "two")
    img.unlink()
    (stage / frame_manifest.NAME).unlink()
    Image.new("RGB", (10, 15)).save(img)
    dest = tmp_path / "absent"
    with pytest.raises(ValueError, match="PNG"):
        review.run(pair, "two", dest, scale=100)
    assert not dest.exists()


def test_reordered_trim_reads_only_the_visible_camera_range(pair):
    from studio.project import Episode

    brief = {
        "title": "Try the trim",
        "shots": [{"id": "two", "in": 2, "out": 8}, {"id": "one", "in": 7, "out": 13}],
        "narration": pair.lines,
        "mix": {},
    }
    path = pair.home / "edits/new/episode.json"
    write(path, brief)
    edit = Episode("fixture@new")
    for scale, samples in [(100, None), (50, 24)]:
        for sh in edit.shots:
            camera, skip = edit.take(sh)
            folder = renderer.folder(pair, camera, scale, samples)
            for i in range(1, camera.count + 1):
                if not skip < i <= skip + sh.count:
                    (folder / f"{i:04d}.png").unlink()
    dest = edit.path("check")
    doc = review.run(edit, "all", dest, scale=100).read_text()
    report = read(dest / "comparison.json")
    assert report["episode"] == "fixture@new" and report["source"] == "fixture"
    a, b = report["shots"]
    assert a["shot"] == "two" and b["shot"] == "one"
    assert (a["first_blender_frame"], b["first_blender_frame"]) == (3, 8)
    assert a["inspect"] == b["inspect"] == []
    assert [p["local"] for p in b["proof"]["frames"]] == list(range(8, 14))
    assert [(m["film"], m["blender"]) for m in b["metrics"]] == [(6 + i, 8 + i) for i in range(6)]
    assert "Film 0 · Blender 3" in doc and "Film 11 · Blender 13" in doc
    with pytest.raises(ValueError, match="alternate outputs"):
        review.run(edit, "all", pair.path("comparison"), scale=100)
    write(path, dict(brief, title="Changed on disk"))
    with pytest.raises(ValueError, match="changed during review"):
        review.run(edit, "all", edit.path("stale"), scale=100)
    assert not edit.path("stale").exists()
