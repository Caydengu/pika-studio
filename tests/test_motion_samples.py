"""Relocated motion checks keep reference and repeatability as separate results."""

from copy import deepcopy
from hashlib import sha256

import numpy as np
from PIL import Image
import pytest

from studio import frame_manifest, motion_samples as seek, package_motion as pack, renderer
from studio.project import digest, fingerprint, read, write
from studio.seek_render import measure
from test_package_guards import studio as studio


def test_selection_is_one_based_and_retains_repeats():
    assert seek.selection(9) == [5, 1, 9, 3, 5]
    assert seek.selection(1) == [1] * 5
    assert seek.selection(3, [2, 3, 1, 3]) == [2, 3, 1, 3]


@pytest.mark.parametrize("frames", [[], [0], [10], [1.0], [False], [True], "3", [1] * 65])
def test_selection_is_bounded(frames):
    with pytest.raises(ValueError):
        seek.selection(9, frames)


def test_tile_origin_and_partial_area():
    a = np.zeros((35, 67, 3), "u1")
    b = a.copy()
    b[:3, 64:] = 255
    result = measure(a, b)
    assert result["worst_tile_xy"] == [64, 32]
    assert result["worst_tile_mean"] == result["maximum"] == 255
    assert result["mean_absolute"] == pytest.approx(255 * 9 / (35 * 67))
    assert result["p99"] == 0
    assert result["over_two"] == result["over_eight"] == result["changed_pixels"] == 9
    assert measure(b, a)["rgb_sha256"] == sha256(b[::-1].tobytes()).hexdigest()
    assert measure(a, a)["worst_tile_xy"] is None
    with pytest.raises(ValueError):
        measure(b[:, :66], a)


def example():
    a = np.zeros((33, 34, 3), "u1")
    b = a.copy()
    b[-1, 0] = 8
    job = dict(order=[1, 1], references={"1": {"sha256": "example"}}, size=[34, 33])
    row = dict(frame=1, reference_sha256="example", **measure(b, a))
    return job, dict(blender="4.2", device="CPU", frames=[row, dict(row, repeat=measure(b, b))])


def test_repeatability_and_parity_are_separate():
    job, raw = example()
    before = deepcopy(raw)
    r = seek.summary(job, raw)
    assert not r["exact_rgb"] and r["repeat_rgb"] and r["repeated_seeks"] == 1
    assert r["frames"][1]["agrees_with_first_seek"]
    assert raw == before
    assert r["repeat_peak_mean"] == 0
    c = np.zeros((33, 34, 3), "u1")
    d = c.copy()
    c[-1, 0] = 8
    d[-1, 0] = 9
    raw["frames"][1]["rgb_sha256"] = measure(d, c)["rgb_sha256"]
    raw["frames"][1]["repeat"] = measure(d, c)
    assert seek.summary(job, raw)["repeat_rgb"] is False
    raw["frames"].pop()
    job["order"].pop()
    assert seek.summary(job, raw)["repeat_rgb"] is None


@pytest.mark.parametrize(
    ("key", "bad"),
    [
        ("frame", True),
        ("frame", 2),
        ("reference_sha256", "wrong"),
        ("mean_absolute", float("nan")),
        ("maximum", False),
        ("maximum", -1),
        ("p99", 23),
        ("worst_tile_xy", [10, 20]),
        ("worst_tile_xy", [64, 32]),
        ("worst_tile_mean", 20),
        ("rgb_sha256", "00" * 30),
        ("rgb_sha256", "ab" * 31 + "0X"),
        ("agrees_with_first_seek", True),
    ],
)
def test_bad_result(key, bad):
    job, raw = example()
    raw["frames"][0][key] = bad
    with pytest.raises(ValueError):
        seek.summary(job, raw)


def test_incomplete_or_spurious_output():
    job, raw = example()
    for data in (
        None,
        {},
        dict(raw, frames=None),
        dict(raw, frames=[]),
        dict(raw, order=[1]),
        dict(raw, device=""),
    ):
        with pytest.raises(ValueError):
            seek.summary(job, data)


@pytest.fixture
def relocated(studio, tmp_path):
    ep, shot, _ = studio
    ep.shots = [shot]
    stage = renderer.render(ep, shot)
    folder = tmp_path / "relocated take" / shot.id
    blob = folder / "cache/0000/716/blobs/mesh.blob"
    blob.parent.mkdir(parents=True)
    blob.write_bytes(b"cache")
    (folder / "still.blend").write_bytes(b"simulation")
    row = dict(name="foam", mesh="ocean", first=0, last=2)
    write(
        folder / "motion.json",
        dict(animated=[row], recorded=[dict(row, directory="//cache/0000", bake_id=716)]),
    )
    recipe = fingerprint(renderer.recipe(ep, shot, 200))
    write(
        folder / "verified.json",
        dict(structure=dict(shot=shot.id, input_digest=recipe, clock=dict(last=1))),
    )
    write(
        folder / "manifest.json",
        dict(schema=pack.SCHEMA, shot=shot.id, recipe_sha256=recipe, files=pack._files(folder)),
    )
    return ep, folder, stage


@pytest.mark.parametrize("change", ["cache", "recipe", "reference", "index", "alias", "missing"])
def test_rejects_bad_source_before_opening_blender(relocated, change):
    ep, folder, stage = relocated
    image = stage / "0001.png"
    if change == "cache":
        next(folder.rglob("*.blob")).write_bytes(b"edited")
    elif change == "recipe":
        (ep.home / "scenes" / "example.py").write_text("changed")
    elif change == "reference":
        Image.new("RGB", ep.size(100), "red").save(image)
    elif change == "index":
        write(stage / frame_manifest.NAME, {})
    elif change == "alias":
        image.rename(image.with_name("other.png"))
        image.symlink_to("other.png")
    else:
        image.unlink()
    with pytest.raises(ValueError):
        seek.source(ep, folder, 100, None, [1])


@pytest.mark.parametrize("damage", [None, "during", "inside", "unindexed"])
def test_report_is_portable_and_bound_to_both_inputs(relocated, monkeypatch, damage):
    ep, folder, stage = relocated
    monkeypatch.setattr(seek, "executable", lambda name: name)
    if damage == "unindexed":
        (stage / frame_manifest.NAME).unlink()
    if damage == "inside":
        monkeypatch.setattr(
            ep, "path", lambda *keys: folder / "injected.json" if keys[0] == "replay" else stage
        )

    def simulate(cmd, env, log, affected):
        assert "--disable-autoexec" in cmd[: cmd.index("--")]
        job = read(cmd[-1])
        assert job["order"] == [1, 1]
        a = np.zeros((16, 12, 3), "u1")
        row = dict(frame=1, reference_sha256=digest(stage / "0001.png"), **measure(a, a))
        write(
            job["report"],
            dict(blender="4.2", device="CPU", frames=[row, dict(row, repeat=measure(a, a))]),
        )
        if damage == "during":
            (folder / "still.blend").write_bytes(b"edited")

    monkeypatch.setattr(renderer, "run_blender", simulate)
    if damage in {"during", "inside"}:
        with pytest.raises(ValueError):
            seek.compare(ep, folder, [1, 1], 100)
        assert not (folder / "injected.json").exists()
        return
    path, data = seek.compare(ep, folder, [1, 1], 100)
    assert read(path) == data
    assert str(folder.parent) not in path.read_text()
    assert data["motion_manifest_sha256"] == digest(folder / "manifest.json")
    assert data["references"]["1"]["index"] == ("unindexed" if damage else "rendered")
    assert data["exact_rgb"] and data["repeat_rgb"]


@pytest.mark.parametrize(
    "case", ["first", "missing", "identity", "bad_pixels", "levels", "counts", "null"]
)
def test_repeat_data_belongs_to_same_render(case):
    job, raw = example()
    a, b = raw["frames"]
    if case == "first":
        a["repeat"] = b["repeat"]
    elif case == "missing":
        b.pop("repeat")
    elif case == "identity":
        b["repeat"]["rgb_sha256"] = "0" * 64
    elif case == "bad_pixels":
        b["repeat"] = {k: v for k, v in a.items() if k not in {"frame", "reference_sha256"}}
    elif case == "levels":
        b["repeat"]["over_two"] = 7
    elif case == "counts":
        b["changed_pixels"] = 33 * 34 + 1
    else:
        b["repeat"] = None
    with pytest.raises(ValueError):
        seek.summary(job, raw)


def test_counts_are_per_pixel_and_strictly_above_threshold():
    a = np.zeros((1, 4, 3), "u1")
    b = np.array([[[0, 0, 0], [2, 2, 2], [8, 0, 2], [9, 33, 128]]], "u1")
    result = measure(a, b)
    assert [result[k] for k in ("changed_pixels", "over_two", "over_eight")] == [3, 2, 1]
