"""Camera-copy safeguards, resume and episode isolation."""

import pytest
from PIL import Image

from studio import angles as a
from studio.project import ROOT, digest, fingerprint, read, write


@pytest.fixture
def plan():
    return read(ROOT / "episodes/habakkuk/art/angles.json")


@pytest.fixture
def unit(tmp_path, plan):
    folder = tmp_path / "visuals"
    cache = folder / "cache" / "0000" / "193"
    cache.mkdir(parents=True)
    (cache / "ocean").write_bytes(b"test")
    (folder / "Views.blend").write_bytes(b"camera")
    write(
        folder / "manifest.json",
        dict(
            schema=a.SCHEMA,
            writers=a.writers(plan),
            plan=plan,
            files=a._files(folder),
            links=[dict(directory="//cache/0000", name="Sea", bake_id=193)],
        ),
    )
    return folder


def test_gallery_clock(plan):
    assert a.check_plan(plan)["frames"] == 54
    assert a._selection("bookends", 54) == [1, 27, 54]
    assert a._selection("all", 3) == [1, 2, 3]
    assert a._selection("3,1", 3) == [1, 3]
    assert a._selection("bookends", 2) == [1, 2]


@pytest.mark.parametrize("value", ["1,1", "0", "-1", "55", "4,", "first", ""])
def test_invalid_frame(value):
    with pytest.raises(ValueError):
        a._selection(value, 54)


@pytest.mark.parametrize(
    "field,change",
    [
        ("id", "../motion"),
        ("shift", [0]),
        ("eye", [[1, 0], [], []]),
        ("lens", False),
        ("roll", [0, 0, float("inf")]),
        ("ease", 1.1),
        ("samples", 0),
        ("fstop", float("nan")),
        ("origin", "extra"),
    ],
)
def test_bad_camera(plan, field, change):
    plan["angles"][0][field] = change
    with pytest.raises(ValueError):
        a.check_plan(plan)


def test_reject_duplicate_and_collapsed_paths(plan):
    one = plan["angles"][0]
    one["id"] = plan["angles"][1]["id"]
    with pytest.raises(ValueError, match="distinct"):
        a.check_plan(plan)
    one["id"] = "macro"
    one["aim"][1] = one["eye"][1]
    with pytest.raises(ValueError, match="on target"):
        a.check_plan(plan)


def test_preset_is_fixed_to_matching_source(plan):
    plan["source"] = "ground"
    with pytest.raises(ValueError, match="preset"):
        a.check_plan(plan)
    plan["preset"] = "alternate.py"
    with pytest.raises(ValueError, match="preset"):
        a.check_plan(plan)
    plan["preset"] = "none"
    assert a.check_plan(plan)["source"] == "ground"


def test_verify_rejects_added_file_symlink_mutation(unit):
    assert a.source_data(unit)["plan"]["source"] == "threshold"
    dst = unit / "side.txt"
    dst.write_text("more")
    with pytest.raises(ValueError, match="missing camera"):
        a.source_data(unit)
    dst.unlink()
    dst.symlink_to(unit / "Views.blend")
    with pytest.raises(ValueError, match="linked files"):
        a.source_data(unit)
    dst.unlink()
    (unit / "cache/0000/193/ocean").write_bytes(b"edited")
    with pytest.raises(ValueError, match="missing camera"):
        a.source_data(unit)


def test_recipe_covers_inputs(unit, tmp_path):
    plan = a.source_data(unit)
    tests = [("rain", 3840, None), ("rain", 1920, None), ("rain", 3840, 7), ("wash", 3840, None)]
    ids = {a.stage_path(tmp_path, a.spec(plan, *row)) for row in tests}
    assert len(ids) == 4
    plan["plan"]["angles"][0]["eye"][0][0] += 0.01
    assert a.stage_path(tmp_path, a.spec(plan, *tests[0])) not in ids
    for row in (("sea", 3840, None), ("rain", 127, None), ("rain", 230, None), ("rain", 3840, 0)):
        with pytest.raises(ValueError):
            a.spec(plan, *row)


def test_frame_and_provenance(unit, tmp_path, monkeypatch):
    root = tmp_path / "frames"
    calls = []

    def invoke(stage, mode, job, pngs):
        assert mode == "render"
        calls.append(job["frames"])
        for path in pngs:
            Image.new("RGB", (256, 128), (123, 84, 99)).save(path)
            write(
                path.with_suffix(".json"),
                dict(frame=int(path.stem), sha256=digest(path), recipe_sha256=job["recipe_sha256"]),
            )

    monkeypatch.setattr(a, "_invoke", invoke)

    def run(frames="1,2", check=False):
        return a.render(unit, root, "rain", 256, 4, frames, "cpu", check)

    with pytest.raises(ValueError, match="outside"):
        a.render(unit, unit / "renders", "rain", 256, 4, "1")
    with pytest.raises(ValueError, match="Missing or changed"):
        run(check=True)
    assert not root.exists()
    out = run()
    assert run() == out and run(check=True) == out
    run("2,3")
    assert calls == [[1, 2], [3]]
    receipt = out / "0002.json"
    raw = read(receipt)
    write(receipt, dict(raw, recipe_sha256="0" * 64))
    with pytest.raises(ValueError, match="Inspect existing"):
        run()
    write(receipt, raw)
    assert raw["recipe_sha256"] == fingerprint(read(out / "recipe.json"))
    modified = out / "0002.png"
    Image.new("RGB", (256, 128), (123, 85, 99)).save(modified)
    with pytest.raises(ValueError, match="Missing or changed"):
        run(check=True)
    with pytest.raises(ValueError, match="Inspect existing"):
        run()
    assert calls == [[1, 2], [3]]


def test_archive_uses_verified_unit_and_all_its_cameras(unit, monkeypatch, tmp_path):
    from studio import archive
    from studio.project import Episode

    calls = []

    def inspect(folder):
        data = a.source_data(folder)
        calls.append(folder)
        data["recipe"] = fingerprint({"test": "water"})
        return data

    monkeypatch.setattr(a, "verify", inspect)
    monkeypatch.setattr(archive, "recipe", lambda *args: {"test": "water"})
    ep = Episode("habakkuk")
    files = archive.views(ep, unit)
    assert calls == [unit]
    assert b"54 local frames" in files["README.md"]
    assert b"82 mm" in files["README.md"]
    assert files["Views/Views.blend"] == unit / "Views.blend"
    assert "Views/manifest.json" in files
    archive_file = archive.publish(tmp_path / "views.zip", files)
    members = archive.inspect_archive(archive_file)
    assert "Views/cache/0000/193/ocean" in members
    assert "Credits/ocean.md" in members
    with monkeypatch.context() as m:
        m.setattr(a, "writers", lambda plan: {"portraits.py": "older source"})
        with pytest.raises(ValueError, match="Rebuild these cameras"):
            archive.views(ep, unit)
    monkeypatch.setattr(archive, "recipe", lambda *args: {"test": "changed"})
    with pytest.raises(ValueError, match="Rebuild these cameras"):
        archive.views(ep, unit)


def test_archive_rejects_changed_camera_recording(unit):
    from studio.archive import views
    from studio.project import Episode

    (unit / "cache" / "0000" / "193" / "ocean").write_bytes(b"replaced")
    with pytest.raises(ValueError, match="Changed or missing"):
        views(Episode("habakkuk"), unit)


def test_near_views_capture_all_background_art_sources(plan):
    expected = {
        "portraits.py",
        "ice_finish.py",
        "short_waves.py",
        "near_sea.py",
        "drop_finish.py",
        "rain_light.py",
        "scenic.py",
    }
    assert expected <= set(a.writers(plan))
    assert not expected.intersection(a.writers(dict(plan, preset="none")))


def test_reframe_provenance_without_changing_the_recording(unit, tmp_path, monkeypatch):
    base = a.source_data(unit)
    ground = next(row for row in base["plan"]["angles"] if row["id"] == "ground")
    proposal = dict(ground, lens=35)
    root = tmp_path / "retakes"
    calls = []

    def render(stage, mode, job, pngs):
        assert mode == "render"
        assert job["plan"] == base["plan"]
        assert job["angle"] == proposal and job["reframe_worker"] == digest(a.RECHECK)
        calls.append(job["frames"])
        for p in pngs:
            Image.new("RGB", (256, 128), (80, 38, 14)).save(p)
            write(
                p.with_suffix(".json"),
                dict(frame=int(p.stem), sha256=digest(p), recipe_sha256=job["recipe_sha256"]),
            )

    monkeypatch.setattr(a, "_invoke", render)
    stage = a.render(unit, root, "ground", 256, 4, "25,26", reframe=proposal)
    assert a.source_data(unit) == base
    assert calls == [[25, 26]] and stage == a.render(
        unit, root, "ground", 256, 4, "26", reframe=proposal, check=True
    )
    for other in [None, dict(proposal, lens=34)]:
        with pytest.raises(ValueError, match="Missing or changed"):
            a.render(unit, root, "ground", 256, 4, "26", check=True, reframe=other)
