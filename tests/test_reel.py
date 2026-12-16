"""Cut points, camera provenance and the actual encoded camera study."""

import ast
from copy import deepcopy
import shutil
import numpy as np
from PIL import Image
import pytest
import soundfile as sf

from episodes.habakkuk.art import tide
from studio import angles, reel, reel_review, archive
from studio.project import ROOT, digest, read, fingerprint, write


ART = ROOT / "episodes/habakkuk/art"


@pytest.fixture
def cameras():
    return {"plan": read(ART / "angles.json")}


@pytest.fixture
def edit():
    return read(ART / "reel.json")


def test_cut_uses_inclusive_local_and_exclusive_master_numbers(cameras, edit):
    film = reel.Study(cameras, edit, 640, 20)
    shot = film.shots[1]
    assert (shot.id, shot.start, shot.end) == ("wing", 46, 70)
    assert shot.local() == range(1, 25)
    assert film.shots[2].local() == range(25, 55)
    assert film.total == 240 and film.mix_samples == 480000
    assert film.size(100) == (640, 320)
    assert set(film.sources) == set(film.grade)
    assert film.sources["ground"]["samples"] == 20
    assert reel.Study(cameras, edit, 3840).sources["rain"]["samples"] == 152


def test_droplets_follow_blender_impacts(edit):
    # Read the literal authored times without executing a Blender script.
    tree = ast.parse((ART / "wet_deck.py").read_text())
    row = next(
        item
        for item in tree.body
        if isinstance(item, ast.Assign) and getattr(item.targets[0], "id", None) == "DROPS"
    )
    impacts = ast.literal_eval(row.value)
    cues, n = tide.cues(edit)
    assert n == 480000
    assert cues["drips"] == pytest.approx([(frame - 1) / 24 for frame, *_ in impacts])
    assert tide.heel_frames() == [11.544, 25.544, 39.544, 53.544]
    feet = [v for v in tide.action_sync(edit)["actions"] if v["camera"] != "rain"]
    assert [v["sample"] for v in feet] == [113088, 141088, 169088, 197088]
    assert [v["camera"] for v in feet] == ["wing", "ground", "ground", "ground"]
    assert np.diff(cues["step"]) == pytest.approx([14 / 24] * 3)
    assert (
        cues["wing"]
        < cues["step"][0]
        < cues["ground"]
        < cues["step"][1]
        < cues["step"][2]
        < cues["step"][3]
        < cues["waterline"]
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("first", 0),
        ("last", 55),
        ("last", 0),
        ("first", 1.0),
        ("last", True),
        ("camera", "nobody"),
        ("camera", "ground"),
    ],
)
def test_broken_plan(cameras, edit, field, value):
    edit["shots"][0][field] = value
    with pytest.raises(ValueError):
        reel.Study(cameras, edit, 640)


def test_wrong_rate_and_unrecognised_look(cameras, edit):
    with pytest.raises(ValueError, match="recording"):
        reel.Study(cameras, dict(edit, fps=25), 640)
    edit["look"]["shots"]["bad"] = {}
    with pytest.raises(ValueError, match="Unknown shot"):
        reel.Study(cameras, edit, 640)


def test_wet_footsteps_need_continuous_walk(edit):
    edit["shots"][2]["first"] += 1
    with pytest.raises(ValueError, match="continuous"):
        tide.cues(edit)
    edit["shots"][2]["first"] -= 1
    edit["shots"][0]["first"] = 19
    with pytest.raises(ValueError, match="audible actions"):
        tide.cues(edit)


@pytest.fixture
def setup(tmp_path, cameras, edit):
    tiny = deepcopy(edit)
    tiny["shots"] = [dict(camera=k, first=5, last=16) for k in ("rain", "wing")]
    del tiny["look"]
    plan = tmp_path / "tiny.json"
    write(plan, tiny)
    src = tmp_path / "unit"
    cache = src / "cache" / "0000" / "197"
    cache.mkdir(parents=True)
    (cache / "data").write_bytes(b"ocean")
    (src / "Views.blend").write_bytes(b"cameras")
    cameras.update(
        schema=angles.SCHEMA,
        files=angles._files(src),
        links=[dict(directory="//cache/0000", name="Wave", bake_id=197)],
    )
    write(src / "manifest.json", cameras)
    cut = reel.Study(cameras, tiny, 256, 2)
    root = tmp_path / "image"
    for j, shot in enumerate(cut.shots):
        recipe = cut.sources[shot.id]
        stage = angles.stage_path(root, recipe)
        write(stage / "recipe.json", recipe)
        for n in shot.local():
            f = stage / f"{n:04}.png"
            arr = np.full((128, 256, 3), 35 + j * 93, dtype=np.uint8)
            arr[:, (n * 7) : (n * 7 + 34), 1] = 224
            Image.fromarray(arr).save(f)
            write(
                f.with_suffix(".json"),
                dict(frame=n, recipe_sha256=fingerprint(recipe), sha256=digest(f)),
            )
    audio = tmp_path / "music.wav"
    x = np.sin(2 * np.pi * 446 * np.arange(48000) / 48000) * 0.168
    sf.write(audio, np.stack((x, x), axis=1), 48000)
    return cut, (src, plan, root, audio, tmp_path / "out", 256, 2)


def test_replaced_frame_in_review_and_during_decode(setup):
    e, (_, _, root, *_) = setup
    f, row = next(reel.plates(e, root))
    f.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="Missing or changed"):
        list(reel.plates(e, root))
    with pytest.raises(ValueError, match="after check"):
        reel.decode(e, 0, f, row)


def test_check_before_assembly(setup):
    e, (src, plan, root, mix, out, width, samples) = setup
    assert reel.check_sound(e, plan, mix) == digest(mix)
    write(mix.parent / "mix.json", {"tracks": {"master": {"sha256": digest(mix)}}, "plan": "changed"})
    with pytest.raises(ValueError, match="Remix"):
        reel.check_sound(e, plan, mix)
    sf.write(mix, np.zeros((47999, 2)), 48000)
    with pytest.raises(ValueError, match="sample"):
        reel.check_sound(e, plan, mix)
    with pytest.raises(ValueError, match="unused"):
        reel.conform(src, plan, root, mix, src / "in", width, samples)


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg required")
def test_camera_study_end_to_end(setup):
    _, args = setup
    movie = reel.conform(*args)
    report = read(movie.with_suffix(".checks.json"))
    sources = read(movie.with_suffix(".study.json"))
    assert report["motion"]["roi_xyxy"] == [0, 0, 256, 128]
    assert report["decoded_frames"] == 24 and report["samples_per_channel"] == 48000
    assert report["near_static"] == []
    assert report["sha256"] == digest(movie) == sources["movie_sha256"]
    assert len(sources["frames"]) == 24 and sources["frames"][12]["local"] == 5
    with pytest.raises(ValueError, match="unused"):
        reel.conform(*args)


def test_film_uses_authored_fractional_drop_times_and_trim(edit, tmp_path, monkeypatch):
    # An impact 0.13 frames into the last visible frame must be heard.
    edit["shots"][0]["first"] = 3
    edit["shots"][0]["last"] = 44
    assert tide.cues(edit)[0]["drips"][-1] == pytest.approx((44.13 - 3) / 24)
    src = tmp_path / "wet_deck.py"
    src.write_text(
        'raise AssertionError("Never execute Blender in the mixer")\n'
        "DROPS=[(5.5,0,0,1),(15.2,0,0,1),(30.75,0,0,1),(40.1,0,0,1)]"
    )
    monkeypatch.setattr(tide, "HOME", tmp_path)
    cues, _ = tide.cues(edit)
    assert cues["drips"] == pytest.approx([(x - 3) / 24 for x in (5.5, 15.2, 30.75, 40.1)])
    meta = tide.action_sync(edit)
    assert [v["sample"] for v in meta["actions"] if v["camera"] == "rain"] == [
        round(s * 48000) for s in cues["drips"]
    ]
    assert meta["writers"]["wet_deck.py"] == digest(src)


@pytest.mark.parametrize(
    "bad",
    [
        "DROPS=authored()",
        "DROPS=[]",
        "DROPS=[]\nDROPS=[]",
        "DROPS=[(4,0,0,1),(2,0,0,2),(3,0,0,4),(4,0,0,5)]",
        "DROPS=[(1,0,0,1),(2,0,0,2),(3,0,0,4),(True,0,0,1)]",
    ],
)
def test_bad_impact_table(tmp_path, bad):
    source = tmp_path / "wet_deck.py"
    source.write_text(bad)
    with pytest.raises(ValueError):
        tide.drop_frames(source)


def test_sync_requires_exact_source_and_audio_sample(setup):
    e, (_, plan, _, mix, *_) = setup
    e.writers = {"wet_deck.py": "a" * 64}
    row = dict(camera="rain", frame=5.44, sample=880)
    sync = {"writers": dict(e.writers), "actions": [row]}
    sound = dict(plan=digest(plan), tracks={"master": {"sha256": digest(mix)}}, sync=sync)

    def test():
        write(mix.parent / "mix.json", sound)
        return reel.check_sound(e, plan, mix)

    assert test() == digest(mix)
    row["sample"] += 1
    with pytest.raises(ValueError, match="sample clock"):
        test()
    row.update(camera="wing", sample=24880)
    assert test() == digest(mix)
    row["frame"] = 17
    with pytest.raises(ValueError, match="outside"):
        test()
    row["frame"] = 5.44
    e.writers["wet_deck.py"] = "b" * 64
    with pytest.raises(ValueError, match="animation"):
        test()


def test_visible_steps_compared_with_independent_geometry(edit):
    from episodes.habakkuk.art import check_boot_contacts as boot

    steps = tide.action_sync(edit)
    receipt = dict(sample_rate=48000, sync=steps)
    tracks = []
    for side, strikes in ((-1, (11, 39)), (1, (25, 53))):
        track = []
        for frame in range(1, 55):
            gap = 0.3 if frame in strikes else 0.1 if frame - 1 in strikes else 2
            y = 70 if frame in strikes else 82 if frame - 1 in strikes else 0
            track.append(
                dict(
                    frame=frame, side=side, along=y, gap=gap, wing=(-0.3, 0.2, 5), ground=(0.52, 0.34, 6)
                )
            )
        tracks.append(track)
    boot.check(tracks, receipt, edit)
    old = deepcopy(receipt)
    old["sync"]["actions"][-1].update(frame=47, sample=184000)
    with pytest.raises(ValueError, match="landing"):
        boot.check(tracks, old, edit)
    tracks[0][10]["wing"] = (0.7, 0.2, 4)
    with pytest.raises(ValueError, match="distance"):
        boot.check(tracks, receipt, edit)
    tracks[0][10]["gap"] = 38
    with pytest.raises(ValueError, match="steps"):
        boot.check(tracks, receipt, edit)


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg required")
def test_cut_revised_exterior_after_original_deck(setup, tmp_path):
    """Exercise real frame checks, one on each side of the unit change."""
    from studio import surfacing

    draft, args = setup
    src, plan, root, mix, out, width, samples = args
    alt = tmp_path / "shore"
    shutil.copytree(src, alt)
    (alt / "Views.blend").write_bytes(b"new surface")
    a = angles.source_data(src)
    b = deepcopy(a)
    b["files"] = angles._files(alt)
    receipt = dict(
        source=a["files"]["Views.blend"],
        writers=surfacing.writers(),
        ice="0" * 64,
        record=dict(points=50, exposed=7, field_sha256="1" * 64),
    )
    b["revision"] = dict(
        parent=fingerprint(a),
        receipt=receipt,
        cameras=list(surfacing.EXTERIOR),
        evidence_sha256=surfacing.evidence(b["files"], receipt),
    )
    write(alt / "manifest.json", b)
    edited = read(plan)
    edited["shots"][-1]["camera"] = "wash"
    write(plan, edited)
    cut = reel.Study(a, edited, width, samples, revised=b, revised_samples=5)
    need = cut.sources["wash"]
    before = angles.stage_path(root, draft.sources["wing"])
    stage = angles.stage_path(root, need)
    write(stage / "recipe.json", need)
    for n in draft.shots[-1].local():
        f = stage / f"{n:04}.png"
        shutil.copyfile(before / f.name, f)
        write(f.with_suffix(".json"), dict(frame=n, recipe_sha256=fingerprint(need), sha256=digest(f)))
    with pytest.raises(ValueError, match="recipe for wash"):
        reel.conform(*args)
    with pytest.raises(ValueError, match="recipe for wash"):
        reel.conform(*args, revised=alt, revised_samples=6)
    movie = reel.conform(*args, revised=alt, revised_samples=5)
    data = read(movie.with_suffix(".study.json"))
    assert data["recipes"]["rain"]["unit"] == data["unit"] == fingerprint(a)
    assert data["recipes"]["wash"]["unit"] == data["revision"]["unit"] == fingerprint(b)
    assert data["revision"]["parent"] == fingerprint(a)
    assert data["frames"][12]["camera"] == "wash"
    assert data["audio_sha256"] == digest(mix)

    review = tmp_path / "revised.zip"
    with pytest.raises(ValueError, match="revised cameras"):
        reel_review.package(src, plan, root, mix, movie, review, samples=2)
    reel_review.package(
        src, plan, root, mix, movie, review, samples=samples, revised=alt, revised_samples=5
    )
    assert len(archive.inspect_archive(review)) == 7


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg required")
def test_study_handoff(setup, tmp_path, monkeypatch):
    import csv
    from zipfile import ZipFile

    film, args = setup
    movie = reel.conform(*args)
    source, plan, images, audio = args[:4]
    out = tmp_path / "review.zip"
    paths = (source, plan, images, audio, movie)
    reel_review.main([*map(str, paths), "--samples", "2", "--out", str(out), "--name", "Study.mp4"])
    checked = archive.inspect_archive(out)
    assert checked["film.checks.json"] == digest(movie.with_suffix(".checks.json"))
    with ZipFile(out) as z:
        assert z.read("MOVIES.sha256").decode() == f"{digest(movie)}  Study.mp4\n"
        rows = list(csv.DictReader(z.read("Frames.csv").decode().splitlines()))
        assert rows[11]["camera"] == "rain" and int(rows[11]["blender_frame"]) == 16
        assert rows[12]["camera"] == "wing" and int(rows[12]["blender_frame"]) == 5
        assert rows[12]["source"] == film.sources["wing"]["unit"]
        assert int(rows[12]["film_frame"]) == 12 and int(rows[12]["first_sample"]) == 24000
        assert len(rows) == 24
        assert b'"timed": 0' in z.read("Timing.json")
    other = out.with_name("new.zip")
    with pytest.raises(ValueError, match="short MP4"):
        reel_review.package(*paths, other, name="../bad.mp4")
    with pytest.raises(ValueError, match="sampling"):
        reel_review.package(*paths, other, samples=3)
    f, _ = next(reel.plates(film, images))
    original = reel_review.verify

    def change(*args, **kwargs):
        val = original(*args, **kwargs)
        f.write_bytes(b"broken")
        return val

    monkeypatch.setattr(reel_review, "verify", change)
    with pytest.raises(ValueError, match="Missing or changed"):
        reel_review.package(*paths, other, samples=2)
    assert not other.exists()


@pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="FFmpeg required")
@pytest.mark.parametrize(
    "what,match",
    [
        ("mix", "Sound differs"),
        ("movie", "Study files"),
        ("study", "selected frames"),
        ("metadata", "decode differs"),
    ],
)
def test_wrong_camera_delivery_cannot_pass(setup, tmp_path, what, match):
    film, args = setup
    src, plan, root, mix = args[:4]
    movie = reel.conform(*args)
    checks = movie.with_suffix(".checks.json")
    study = movie.with_suffix(".study.json")
    d = read(study)
    if what == "mix":
        sf.write(mix, np.zeros((48000, 2)), 48000)
    if what == "movie":
        movie.write_bytes(b"substituted")
    if what == "study":
        d["frames"][9]["local"] += 1
        write(study, d)
    if what == "metadata":
        write(checks, read(checks) | {"decoded_frames": 25})
        write(study, d | {"checks_sha256": digest(checks)})
    out = tmp_path / "absent.zip"
    with pytest.raises(ValueError, match=match):
        reel_review.package(src, plan, root, mix, movie, out, samples=2)
    assert not out.exists()


def test_camera_retake_leaves_five_other_views_and_clock_alone(cameras, edit, tmp_path):
    old = deepcopy(edit)
    old.pop("reframes", None)
    film = reel.Study(cameras, old, 3840)
    take = deepcopy(film.sources["ground"]["angle"])
    take["lens"] = 35
    take["samples"] = 112
    updated = dict(old, reframes={"ground": take})
    revised = reel.Study(cameras, updated, 3840)
    assert revised.total == film.total and revised.mix_samples == film.mix_samples
    assert tide.action_sync(updated) == tide.action_sync(old)
    for name, original in film.sources.items():
        if name == "ground":
            changed = revised.sources[name]
            assert changed["angle"]["lens"] == 35 and changed["samples"] == 112
            assert changed["unit"] == original["unit"] and "reframe_worker" not in original
            assert changed["reframe_worker"] == digest(angles.RECHECK)
            assert angles.stage_path(tmp_path, original) != angles.stage_path(tmp_path, changed)
        else:
            assert original == revised.sources[name]
    assert film.sources["ground"]["angle"]["lens"] == 48
    assert reel.Study(cameras, updated, 3840, 20).sources["ground"]["samples"] == 20


def test_unused_or_invalid_camera_changes_cannot_enter_study(cameras, edit):
    original = next(row for row in cameras["plan"]["angles"] if row["id"] == "ground")
    variants = [
        None,
        [],
        {"ground": None},
        {"ground": original},
        {"bogus": dict(original, lens=35)},
        {"ground": dict(original, id="wing")},
        {"ground": dict(original, lens=0)},
        {"ground": dict(original, lens=float("nan"))},
        {"ground": dict(original, callback="file")},
        {"ground": dict(original, eye=original["aim"])},
    ]
    for item in variants:
        with pytest.raises(ValueError):
            reel.Study(cameras, dict(edit, reframes=item), 3840)
