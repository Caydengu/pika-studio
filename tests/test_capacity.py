"""Render surveys use current geometry, exact parent trims and matched frame records."""

import json

import pytest
from PIL import Image

from studio.capacity import estimate, summary
from studio.frame_manifest import NAME
from studio.project import write
from studio.renderer import folder
from test_provenance import ep as ep
from test_alternates import edit as edit


def sample(path, n, value, size=None):
    dst = path / f"{n:04}.png"
    return json.dumps(dict(frame=n, seconds=value, bytes=size or dst.stat().st_size)) + "\n"


def test_new_recipe_is_unknown_and_read_only(ep):
    before = set(ep.build_root.rglob("*"))
    report = estimate(ep, scale=200)
    assert before == set(ep.build_root.rglob("*"))
    t = report["totals"]
    assert t["available"] == 0 and t["missing"] == 24
    assert t["unknown_time"] == ["one", "two"]
    assert t["pending_seconds"] is None and t["pending_png_bytes"] is None
    assert report["shots"][0]["probe_frames"] == [1, 8, 16]
    assert "No timings" in summary(report)
    assert estimate(ep, samples=3)["totals"]["available"] == 8


def test_untimed_finished_frames_do_not_force_rebuild(ep):
    r = estimate(ep, check=True)
    t = r["totals"]
    assert t["available"] == 24 and t["unindexed"] == 0
    assert t["measured_seconds"] == 0 and t["timed"] == 0
    assert t["pending_seconds"] == 0 and t["unknown_time"] == []


def test_latest_complete_sample_and_timing_outliers(ep):
    d = folder(ep, ep.shots[1], 100)
    log = d / "timing.jsonl"
    lines = [
        sample(d, 1, 100),
        sample(d, 2, 1),
        sample(d, 1, 2),
        sample(d, 3, 12),
        sample(d, 4, 10),
        sample(d, 4, 0.01, 52),
        sample(d, 5, True),
        sample(d, 6, float("nan")),
        sample(d, 7, -0.01),
        "{}\n",
        '{"frame":',
    ]
    log.write_text("".join(lines))
    (d / "0005.png").unlink()
    (d / "0006.png").write_bytes(b"bad")
    (d / ".0006.part.png").write_bytes((d / "0001.png").read_bytes())
    r = estimate(ep, "two", check=True)
    row = r["shots"][0]
    assert row["available"] == 6 and row["missing"] == [[5, 6]]
    assert row["bad_log_rows"] == 5 and row["timed"] == 3 and row["untimed"] == 3
    assert row["median_seconds"] == 2 and row["p90_seconds"] == 12
    assert row["measured_seconds"] == 15
    assert r["totals"]["pending_seconds"] == 4
    assert r["totals"]["slower_seconds"] == 24
    assert r["totals"]["pending_png_bytes"] > 0
    assert row["probe_frames"] == [4, 8]


def test_no_false_total_when_one_shot_is_cold(ep):
    d = folder(ep, ep.shots[1], 100)
    (d / "timing.jsonl").write_text(sample(d, 1, 3))
    (d / "0007.png").unlink()
    a = folder(ep, ep.shots[0], 100)
    (a / "0001.projection.json").unlink()
    res = estimate(ep)
    assert res["shots"][0]["missing"] == [[1, 1]]
    assert res["totals"]["pending_seconds"] is None
    assert res["totals"]["estimated_subset_seconds"] == 3


def test_check_separates_hash_mismatch_from_missing_index(ep):
    d = folder(ep, ep.shots[1], 100)
    Image.new("RGB", ep.size(100), (75, 7, 200)).save(d / "0005.png")
    assert estimate(ep)["totals"]["available"] == 24
    strict = estimate(ep, check=True)
    assert strict["totals"]["available"] == 23
    assert strict["totals"]["mismatched"] == 1 and strict["totals"]["missing"] == 0
    (d / NAME).unlink()
    assert estimate(ep, check=True)["totals"]["unindexed"] == 8


def test_edit_only_sees_selected_original_ranges(edit):
    from studio import renderer

    renderer.DRIVER.parent.mkdir(exist_ok=True)
    renderer.DRIVER.write_text("# synthetic renderer")
    result = estimate(edit)
    assert result["source"] == "demo" and result["totals"]["missing"] == 48
    assert [r["probe_frames"] for r in result["shots"]] == [[5, 16, 28], [3, 14, 26]]
    d = folder(edit.parent, edit.parent.shots[0], 100)
    d.mkdir(parents=True)
    write(d / "recipe.json", renderer.recipe(edit.parent, edit.parent.shots[0], 100))
    for n in [1, 3, 26, 27]:
        Image.new("RGB", edit.size(100), (9, 17, 39)).save(d / f"{n:04}.png")
    (d / "timing.jsonl").write_text("".join(sample(d, n, n) for n in [1, 3, 26, 27]))
    r = estimate(edit, "a")["shots"][0]
    assert r["available"] == 2 and r["measured_seconds"] == 29
    assert r["missing"] == [[4, 25]] and r["probe_frames"] == [14]


def test_reject_stale_marker_alias_and_duplicate_shots(ep):
    with pytest.raises(ValueError, match="once"):
        estimate(ep, "one,one")
    d = folder(ep, ep.shots[1], 100)
    (d / "timing.jsonl").symlink_to(d / "recipe.json")
    with pytest.raises(ValueError, match="regular timing"):
        estimate(ep)
    (d / "recipe.json").write_text("{}")
    with pytest.raises(ValueError, match="Wrong recipe"):
        estimate(ep)
