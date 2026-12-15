"""Render surveys use current geometry, exact parent trims and matched frame records."""

import json

import pytest
from PIL import Image

from studio.capacity import estimate, summary, editions, edition_table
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


def _driver():
    from studio import renderer

    renderer.DRIVER.parent.mkdir(exist_ok=True)
    renderer.DRIVER.write_text("# synthetic renderer")


def test_count_each_take_frame_once(edit):
    _driver()
    result = editions([edit, edit.parent], check=True)
    first, last = result["editions"]
    assert (first["frames"], first["new"], first["shared"]) == (48, 48, 0)
    assert (last["frames"], last["new"], last["shared"]) == (90, 42, 48)
    assert (result["totals"]["new"], result["totals"]["missing"]) == (90, 90)
    assert not result["totals"]["all_timed"] and not result["totals"]["all_indexed"]
    assert [s["ranges"] for s in last["shots"]] == [[[1, 2], [27, 30]], [[1, 30]], [[1, 4], [29, 30]]]
    text = edition_table(result)
    assert "a · 1–2, 27–30" in text and "Only a subset" in text
    reverse = editions([edit.parent, edit])
    assert reverse["totals"] == result["totals"]
    assert reverse["editions"][-1]["new"] == 0 and reverse["editions"][-1]["shots"] == []


def test_incremental_cost_and_byte_matching(edit):
    from studio import renderer

    _driver()
    source = edit.parent
    shot = source.shots[0]
    d = folder(source, shot, 100)
    d.mkdir(parents=True)
    write(d / "recipe.json", renderer.recipe(source, shot, 100))
    for i in (2, 3, 15, 26, 27, 28):
        Image.new("RGB", edit.size(100), (i, 17, 39)).save(d / f"{i:04}.png")
    (d / "timing.jsonl").write_text(
        "".join(sample(d, i, i) for i in (2, 3, 15, 26, 27)) + sample(d, 28, 28, size=1)
    )
    result = editions([edit, source], check=True)
    first, last = result["editions"]
    assert first["timed"] == 3 and first["measured_seconds"] == 44
    assert last["timed"] == 2 and last["measured_seconds"] == 29
    assert last["unindexed"] == 3 and last["available"] == 3
    assert last["shots"][0]["missing"] == [[1, 1], [29, 30]]
    assert result["totals"]["measured_seconds"] == 73
    assert result["totals"]["unindexed"] == 6
    assert result["totals"]["png_bytes"] == sum(p.stat().st_size for p in d.glob("*.png"))


def test_reject_unrelated_editions(edit, tmp_path):
    from studio.project import Episode

    _driver()
    with pytest.raises(ValueError, match="distinct edits"):
        editions([edit, edit])
    with pytest.raises(ValueError, match="same source"):
        editions([edit, Episode("demo", build_root=tmp_path / "other")])
    with pytest.raises(ValueError, match="scale and samples"):
        editions([edit, edit.parent], samples=True)


def test_editions_json_command(edit, monkeypatch, capsys):
    from studio import capacity

    _driver()
    monkeypatch.setattr(
        "sys.argv", ["cap", "--episode", edit.name, "--also", edit.parent.name, "--json"]
    )
    capacity.main()
    result = json.loads(capsys.readouterr().out)
    assert result["totals"]["new"] == 90 and result["editions"][1]["shared"] == 48
    monkeypatch.setattr(
        "sys.argv", ["cap", "--episode", edit.name, "--also", edit.parent.name, "--shots", "a"]
    )
    with pytest.raises(SystemExit):
        capacity.main()


def test_real_three_way_split():
    from studio.project import Episode
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as tmp:
        eps = [Episode(k, build_root=tmp) for k in ["habakkuk@feature", "habakkuk@short", "habakkuk"]]
        report = editions(eps, scale=200)
    assert report["size"] == [2160, 3840]
    assert [(e["new"], e["shared"]) for e in report["editions"]] == [(1393, 0), (23, 1057), (90, 1278)]
    assert report["totals"]["new"] == 1506
    assert report["editions"][1]["shots"][0]["ranges"] == [[2, 6], [53, 53]]
