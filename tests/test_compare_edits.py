"""A two-second conform with reordered ranges, checked by the ordinary release path."""

import json
import os
import shutil

import numpy as np
from PIL import Image
import pytest
import soundfile as sf

from studio import (
    compare_edits as compare,
    finish,
    frame_manifest,
    project,
    renderer,
    retention,
    sound,
    masters,
    titles,
)
from studio.project import Episode, digest, fingerprint, read, write
from studio.verify import verify


@pytest.fixture(scope="module")
def releases(tmp_path_factory):
    if not all(shutil.which(os.getenv(cmd.upper(), cmd)) for cmd in ("ffmpeg", "ffprobe")):
        pytest.skip("Local playback fixtures need FFmpeg and FFprobe")
    root = tmp_path_factory.mktemp("editions")
    home = root / "episodes/demo"
    (home / "scenes").mkdir(parents=True)
    driver = home / "scenes/plate.py"
    driver.write_text("# test plates")
    write(
        home / "source/claims.json",
        dict(
            claims={"fact": dict(basis="test", sources=["ref"])},
            references={"ref": dict(url="https://example.org", locator="page")},
        ),
    )
    common = dict(
        title="Private title </script>", mix={}, narration=[dict(id="one", text="Sea", claims=["fact"])]
    )
    write(
        home / "episode.json",
        dict(
            **common,
            size=[216, 384],
            audio_rate=48000,
            fps=24,
            frames=48,
            shots=[
                dict(
                    id=name,
                    start=start,
                    end=start + 24,
                    module="plate",
                    kind="illustration",
                    purpose="Test",
                    inputs=[],
                )
                for name, start in [("sea", 0), ("sky", 24)]
            ],
        ),
    )
    write(
        home / "edits/short/episode.json",
        dict(**common, shots=[{"id": "sky", "in": 4, "out": 22}, {"id": "sea", "in": 2, "out": 20}]),
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(project, "ROOT", root)
        patch.setattr(renderer, "ROOT", root)
        patch.setattr(renderer, "DRIVER", driver)
        base, short = Episode("demo"), Episode("demo@short")
        for shot in base.shots:
            stage = renderer.folder(base, shot, 100)
            write(stage / "recipe.json", renderer.recipe(base, shot, 100))
            for n in shot.frames("all"):
                # Deliberately repeat some pictures across different source positions.
                image = Image.new("RGB", base.size(100), (36 + (n % 10) * 5, 75 + shot.start, 120))
                image.save(stage / f"{n:04d}.png")
            frame_manifest.approve_existing(base, shot)
        movies = []
        for ep in (base, short):
            write(ep.home / "edit/captions.json", [[0, ep.total, "Sea"]])
            write(ep.home / "voice/edits.json", [[0, ep.seconds, 0]])
            write(ep.home / "voice/timings.json", [dict(word="Sea", start=0.05, end=1)])
            sf.write(ep.home / "voice/take.flac", 0.1 * np.sin(np.arange(ep.mix_samples) * 0.1), ep.sr)
            sound.mix(ep)
            movie = finish.cut(ep, ep.shots, 100, None)
            verify(ep, movie, release="captioned", check_frames=True)
            movies.append(movie)
    return movies


@pytest.fixture
def pair(releases, tmp_path):
    # A renamed local delivery contains no project sources.
    movies = []
    for path, name in zip(releases, ("one", "two"), strict=True):
        movie = tmp_path / (name + ".mp4")
        for ext in (".mp4", ".cut.json", ".checks.json"):
            shutil.copyfile(path.with_suffix(ext), movie.with_suffix(ext))
        movies.append(movie)
    return movies


def test_checked_pair_and_export(pair, tmp_path):
    a, b = pair
    info = compare.comparison(a, b)
    assert info == dict(
        fps=24,
        films=[dict(sha256=digest(a), frames=48), dict(sha256=digest(b), frames=36)],
        runs=[[2, 18, 18, "sea", 3], [28, 0, 18, "sky", 5]],
    )
    assert compare.comparison(b, a)["runs"] == [[0, 28, 18, "sky", 5], [18, 2, 18, "sea", 3]]
    out = tmp_path / "pair.html"
    compare.main([str(a), str(b), "--out", str(out)])
    html = out.read_text()
    original = compare.PLAYER.read_text()
    body = html.split('<script id="editionMap" type="application/json">')[1].split("</script>")[0]
    assert json.loads(body) == info and len(body) < 512
    assert (
        original.replace(
            compare.MARKER, f'<script id="editionMap" type="application/json">{body}</script>'
        )
        == html
    )
    for private in (
        str(tmp_path),
        a.name,
        b.name,
        "Private title",
        read(a.with_suffix(".cut.json"))["png_sha256"][2],
    ):
        assert private not in html
    assert "connect-src 'none'" in html and "media-src blob:" in html
    with pytest.raises(ValueError, match="separate"):
        compare.export(a, b, compare.PLAYER)


def mutate(path, change):
    receipt = path.with_suffix(".cut.json")
    data = read(receipt)
    data.pop("receipt_sha256")
    change(data)
    write(receipt, data | dict(receipt_sha256=fingerprint(data)))
    checks = path.with_suffix(".checks.json")
    write(checks, read(checks) | dict(cut_receipt_sha256=digest(receipt)))


def test_changed_png_and_recipe_never_match(pair):
    a, b = pair

    def rerender(data):
        data["png_sha256"][1] = data["source_frames"][1][0] = fingerprint("different")
        data["inputs"]["shots"][1]["recipe_sha256"] = fingerprint("another take")

    mutate(b, rerender)
    assert compare.comparison(a, b)["runs"] == [[28, 0, 1, "sky", 5], [30, 2, 16, "sky", 7]]
    mutate(b, lambda d: d["inputs"]["shots"][0].update(recipe_sha256=fingerprint("other")))
    with pytest.raises(ValueError, match="No shared"):
        compare.comparison(a, b)


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d["inputs"]["shots"][0].update(source_in=-1, source_out=17),
        lambda d: d["inputs"]["shots"][0].update(source_in=True),
        lambda d: d["inputs"]["shots"][0].update(source_in=7, source_out=25),
        lambda d: d["inputs"]["shots"][0].update(source_out=23),
        lambda d: d["inputs"]["shots"][1].update(id="sky"),
        lambda d: d["inputs"]["shots"][1].update(start=17),
        lambda d: d["inputs"]["shots"][1].update(id="</script>"),
        lambda d: d["inputs"].update(source_episode_file_sha256=fingerprint("other")),
        lambda d: d["inputs"].update(fps=25),
        lambda d: d["inputs"].update(scale=50),
        lambda d: d["inputs"]["audio"].update(kind="external"),
        lambda d: d["source_frames"].pop(),
        lambda d: d["source_frames"][0].__setitem__(2, "unknown"),
        lambda d: d["png_sha256"].reverse(),
    ],
)
def test_malformed_resealed_receipts(pair, change):
    a, b = pair
    mutate(b, change)
    with pytest.raises(ValueError):
        compare.comparison(a, b)


@pytest.mark.parametrize(
    "update",
    [
        dict(scope="technical"),
        dict(delivery_verified=1),
        dict(kind="preview"),
        dict(decoded_frames=35),
        dict(sha256="x"),
        dict(cut_receipt_sha256="x"),
        dict(release="graphics-only"),
    ],
)
def test_release_report_drift(pair, update):
    a, b = pair
    checks = b.with_suffix(".checks.json")
    write(checks, read(checks) | update)
    with pytest.raises(ValueError):
        compare.comparison(a, b)


def test_wrong_files_cannot_replace_existing_page(pair, tmp_path):
    a, b = pair
    out = tmp_path / "report.html"
    out.write_text("keep")
    with pytest.raises(ValueError, match="distinct"):
        compare.export(a, a, out)
    b.write_bytes(b.read_bytes()[::-1])
    with pytest.raises(ValueError, match="Movie differs"):
        compare.export(a, b, out)
    b.with_suffix(".cut.json").unlink()
    with pytest.raises(FileNotFoundError):
        compare.export(a, b, out)
    assert out.read_text() == "keep"


def test_receipt_checksum_still_checked_when_report_rebound(pair):
    a, b = pair
    receipt = b.with_suffix(".cut.json")
    checks = b.with_suffix(".checks.json")
    write(receipt, read(receipt) | dict(receipt_sha256="0" * 64))
    write(checks, read(checks) | dict(cut_receipt_sha256=digest(receipt)))
    with pytest.raises(ValueError, match="Damaged cut"):
        compare.comparison(a, b)


def test_retention_export_and_release_drift(releases, tmp_path, monkeypatch):
    root = next(p.parent for p in releases[0].parents if p.name == "build")
    monkeypatch.setattr(project, "ROOT", root)
    a, b = releases
    row = retention.snapshot(a)
    assert row["intervals"][0]["picture"] == "sea"
    assert row["intervals"][0]["local"] == 1
    page = tmp_path / "cut.html"
    got = retention.export(b, page)
    assert got["movie_sha256"] == digest(b)
    assert got["preview_sha256"] == digest(page)
    html = page.read_text()
    assert "Private title </script>" not in html
    payload = json.loads(html.split('id="cut">')[1].split("</script>", 1)[0])
    assert payload["title"] == "Private title </script>"
    assert len(payload["strip"]) == got["stills"] == 36
    assert len(payload["intervals"]) == 100
    assert payload["intervals"][0]["picture"] == "sky"
    assert payload["intervals"][0]["local"] == 5
    assert payload["intervals"][-1]["local"] == 20
    assert payload["intervals"][-1]["cards"] == ["Sea"]
    with pytest.raises(ValueError, match="new HTML"):
        retention.export(a, page)
    sheet = root / "episodes/demo/edits/short/edit/captions.json"
    saved = sheet.read_bytes()
    try:
        sheet.write_bytes(saved + b"\n")
        with pytest.raises(ValueError, match="caption sheet"):
            retention.snapshot(b)
    finally:
        sheet.write_bytes(saved)


def test_retention_rechecks_after_extraction(releases, tmp_path, monkeypatch):
    root = next(p.parent for p in releases[0].parents if p.name == "build")
    monkeypatch.setattr(project, "ROOT", root)

    def change(_movie, _rows):
        monkeypatch.setattr(retention, "snapshot", lambda m: {})
        return {}

    monkeypatch.setattr(retention, "pictures", change)
    out = tmp_path / "draft.html"
    with pytest.raises(ValueError, match="changed during extraction"):
        retention.export(releases[0], out)
    assert not out.exists()


@pytest.fixture
def active_edit(releases, monkeypatch):
    root = next(p.parent for p in releases[0].parents if p.name == "build")
    monkeypatch.setattr(project, "ROOT", root)
    monkeypatch.setattr(renderer, "ROOT", root)
    monkeypatch.setattr(renderer, "DRIVER", root / "episodes/demo/scenes/plate.py")
    return Episode("demo@short")


def test_full_master_recovers_after_first_encode(active_edit, monkeypatch):

    ep = active_edit
    label = "River"
    target = ep.path("masters", label)
    working = target.with_name(".River.working")
    cut = finish.cut
    encoded = []

    def stop(*args, **opts):
        if opts["graphics_only"]:
            raise RuntimeError("Interrupted on purpose")
        encoded.append(opts["output"].name)
        return cut(*args, **opts)

    monkeypatch.setattr(finish, "cut", stop)
    with pytest.raises(RuntimeError, match="on purpose"):
        masters.build(ep, label, clean=True)
    assert encoded == ["River.mp4"]
    assert not target.exists() and (working / "River.checks.json").is_file()
    with pytest.raises(ValueError, match="Settings or inputs"):
        masters.build(ep, label, clean=True, resume=True, crf=12)

    def recover(*args, **opts):
        encoded.append(opts["output"].name)
        return cut(*args, **opts)

    monkeypatch.setattr(finish, "cut", recover)
    folder = masters.build(ep, label, clean=True, resume=True)
    assert encoded == ["River.mp4", "River-graphics.mp4", "River-clean.mp4"]
    assert not working.exists() and folder == target
    assert read(folder / "River-parity.json")["status"] == "pass"
    from zipfile import ZipFile
    from studio.archive import inspect_archive

    reports = folder / "River-review.zip"
    entries = inspect_archive(reports)
    assert not any(name.endswith(".mp4") for name in entries)
    assert entries["River.srt"] == digest(folder / "River.srt")
    with ZipFile(reports) as z:
        rows = z.read("MOVIES.sha256").decode().splitlines()
        assert sorted(rows) == sorted(f"{digest(m)}  {m.name}" for m in folder.glob("*.mp4"))
    assert (folder / "River.srt").read_bytes() == titles.export(ep).read_bytes()
    table = {x[66:]: x[:64] for x in (folder / "SHA256SUMS").read_text().splitlines()}
    assert table == {f.name: digest(f) for f in folder.iterdir() if f.name != "SHA256SUMS"}
    with pytest.raises(ValueError, match="unused"):
        masters.build(ep, label)


@pytest.mark.parametrize("value", ["../oops", "-C", "", "a a", "a.txt", "x" * 128])
def test_master_stem_is_a_name(active_edit, value):

    with pytest.raises(ValueError, match="filename"):
        masters.build(active_edit, value)


def test_master_resumption_does_not_adopt_foreign_files(active_edit, tmp_path):

    target = active_edit.path("masters", "Other")
    with pytest.raises(ValueError, match="No direct"):
        masters.build(active_edit, "Other", resume=True)
    working = target.with_name(".Other.working")
    working.mkdir(parents=True)
    untouched = tmp_path / "keep"
    untouched.write_text("do not touch")
    (working / "plan.json").symlink_to(untouched)
    with pytest.raises(ValueError, match="Inspect leftover"):
        masters.build(active_edit, "Other", resume=True)
    assert untouched.read_text() == "do not touch"
    assert not target.exists()


def test_story_timing_reaches_review_zip(active_edit):
    from studio.archive import inspect_archive
    from studio import holds

    ep = active_edit
    rule = ep.home / "edit/holds.json"
    clock = ep.path("audio/voice.words.json")
    original = clock.read_bytes()
    try:
        write(rule, [dict(before="Sea", min_frames=10, max_frames=14)])
        write(clock, [dict(word="Sea", start=0.05, end=0.4)])
        with pytest.raises(ValueError, match="Stale word clock"):
            holds.report(ep)
        clock.write_bytes(original)
        folder = masters.build(ep, "Story")
        report = folder / "Story-holds.json"
        assert read(report)["holds"][0]["hold_frames"] == 12
        assert inspect_archive(folder / "Story-review.zip")[report.name] == digest(report)
    finally:
        rule.unlink(missing_ok=True)
        clock.write_bytes(original)


def test_short_preview_keeps_decoded_prefix_and_silence(active_edit, releases):
    from studio import excerpt

    out = active_edit.path("screening", "early.mp4")
    info = excerpt.export(active_edit, releases[1], out, 35, slack=6, fade_ms=20)
    assert 29 <= info["frames"] <= 35 and digest(out) == info["movie_sha256"]
    assert info["audio_range_samples"] == [0, info["frames"] * 2000]
    assert info["fade_samples"] == 960
    assert read(out.with_suffix(".excerpt.json")) == info
    with pytest.raises(ValueError, match="new movie"):
        excerpt.export(active_edit, releases[1], out, 36)


def test_no_export_with_word_under_fade_or_missing_picture(active_edit, releases, monkeypatch):
    from studio import excerpt

    out = active_edit.path("screening", "interrupted.mp4")
    with pytest.raises(ValueError, match="crosses"):
        excerpt.export(active_edit, releases[1], out, 36, fade_ms=510)
    with pytest.raises(ValueError, match="crosses"):
        excerpt.export(active_edit, releases[1], out, 17, slack=10)
    original = excerpt._decoded
    monkeypatch.setattr(
        excerpt,
        "_decoded",
        lambda path, n: "changed" if path.name == "review.mp4" else original(path, n),
    )
    with pytest.raises(ValueError, match="pictures differ"):
        excerpt.export(active_edit, releases[1], out, 36)
    assert not out.exists() and not out.with_suffix(".excerpt.json").exists()


def test_partial_cut_before_voice_ends_rejected(active_edit):
    from studio import excerpt

    piece = finish.cut(
        active_edit, active_edit.shots[:1], 100, None, output=active_edit.path("partial-first.mp4")
    )
    with pytest.raises(ValueError, match="crosses"):
        excerpt.export(active_edit, piece, active_edit.path("partial-out.mp4"), 18)
    piece = finish.cut(
        active_edit, active_edit.shots[1:], 100, None, output=active_edit.path("partial-last.mp4")
    )
    with pytest.raises(ValueError, match="crosses"):
        excerpt.export(active_edit, piece, active_edit.path("partial-out.mp4"), 18)


def test_excerpt_rejects_wrong_cut_and_wrong_directory(active_edit, releases, tmp_path):
    from studio import excerpt

    with pytest.raises(ValueError, match="inside this edit"):
        excerpt.export(active_edit, releases[1], tmp_path / "outside.mp4", 36)
    with pytest.raises(ValueError, match="current cut"):
        excerpt.export(active_edit, releases[0], active_edit.path("outside.mp4"), 36)
    copied = tmp_path / "copy.mp4"
    copied.write_bytes(releases[1].read_bytes() + b"changed")
    shutil.copyfile(releases[1].with_suffix(".cut.json"), copied.with_suffix(".cut.json"))
    with pytest.raises(ValueError, match="receipt changed"):
        excerpt.export(active_edit, copied, active_edit.path("unsigned.mp4"), 36)


def test_glint_sheet_uses_trimmed_ranges_and_camera_changes(pair, tmp_path):
    from studio import glints

    cut = pair[1]
    check = cut.with_suffix(".checks.json")
    report = read(check)
    report["motion"]["authored_cuts"].insert(0, dict(frame=10, mark="macro"))
    write(check, report)
    output = tmp_path / "light.html"
    result = glints.export(cut, output)
    assert result["sha256"] == digest(cut) and result["checks_sha256"] == digest(check)
    assert [x["source_in"] for x in result["sections"]] == [4, 14, 2]
    assert result["results"][1]["probes"][0]["local_blender"] == 16
    assert [r["frame"] for section in result["results"] for r in section["probes"]] == [
        *range(1, 9),
        *range(11, 17),
        *range(19, 35),
    ]
    assert read(output.with_suffix(".json")) == result
    assert output.read_text().count("data:image/jpeg;base64,") == 12
    assert "Private title" not in output.read_text()
    with pytest.raises(ValueError, match="fresh"):
        glints.export(cut, output)
    report["motion"]["authored_cuts"] = [dict(frame=10, mark="macro")]
    write(check, report)
    with pytest.raises(ValueError, match="motion boundaries"):
        glints.scan(cut)


def test_report_rechecks_selected_movie_after_decoding(pair, tmp_path, monkeypatch):
    from studio import glints

    original = glints._decode

    def change(file, info):
        yield from original(file, info)
        with file.open("ab") as f:
            f.write(b"later")

    monkeypatch.setattr(glints, "_decode", change)
    dest = tmp_path / "film.html"
    with pytest.raises(ValueError, match="Movie differs"):
        glints.export(pair[0], dest)
    assert not dest.exists() and not dest.with_suffix(".json").exists()


@pytest.mark.parametrize("x,y", [(0, 0), (1, 3), (15, 12), (24, 14)])
def test_moving_square_includes_both_edges(x, y):
    from studio import sizes

    a = np.zeros((32, 42, 3), np.uint8)
    b = a.copy()
    b[y : y + 18, x : x + 18] = [20, 70, 90]
    assert sizes.locate(a, b, 18) == dict(
        box=[x, y, x + 18, y + 18], local=60.0, mean=round(18**2 * 60 / (32 * 42), 6)
    )
    assert sizes.locate(a, a, 18)["mean"] == 0
    with pytest.raises(ValueError, match="outside"):
        sizes.locate(a, b, 33)


def test_delivery_formats(active_edit, tmp_path, monkeypatch):
    from studio import sizes
    from io import BytesIO

    ep = active_edit
    for shot in ep.parent.shots:
        folder = renderer.folder(ep.parent, shot, 200)
        write(folder / "recipe.json", renderer.recipe(ep.parent, shot, 200))
        for n in shot.frames("all"):
            im = Image.new("RGB", ep.parent.size(200), (41 + n * 3, 75 + shot.start, 120))
            im.save(folder / f"{n:04d}.png")
        frame_manifest.approve_existing(ep.parent, shot, 200)
    reduced = ep.path("small.mp4")
    native = ep.path("large.mp4")
    for level, mp4 in enumerate([reduced, native]):
        finish.cut(ep, ep.shots, 200, None, output=mp4, native=bool(level))
        verify(ep, mp4, release="captioned", check_frames=True, uhd=bool(level))
    dest = tmp_path / "desk"
    sizes.main([str(reduced), str(native), "--out", str(dest)])
    page = (dest / "index.html").read_text()
    data = read(dest / "frames.json")
    assert data["sizes"] == [[216, 384], [432, 768]]
    assert data["movies"][0]["sha256"] == digest(reduced)
    assert data["movies"][1]["sha256"] == digest(native)
    assert data["frames"] == 36
    assert data["timeline_samples_per_channel"] == 72000
    assert [i["frame"] for s in data["shots"] for i in s["frames"]] == list(range(36))
    assert [(s["id"], len(s["frames"])) for s in data["shots"]] == [("sky", 18), ("sea", 18)]
    assert page.count("data:image/png;base64,") == 6
    assert "Private title &lt;/script&gt;" in page and str(tmp_path) not in page
    assert all(0 < s["peak"]["local"] < 100 for s in data["shots"])
    with pytest.raises(ValueError, match="new output"):
        sizes.export(reduced, native, dest)
    with pytest.raises(ValueError, match="Supply"):
        sizes.export(native, reduced, tmp_path / "x")
    with pytest.raises(ValueError, match="Incomplete"):
        sizes._picture(BytesIO(b"bad"), 2, 1)
    monkeypatch.setattr(sizes, "_audio", lambda m: dict(samples_per_channel=72000, sha256=digest(m)))
    with pytest.raises(ValueError, match="stereo"):
        sizes.export(reduced, native, tmp_path / "x")
    mutate(native, lambda d: d["inputs"].update(crf=19))
    with pytest.raises(ValueError, match="Match the edit"):
        sizes.export(reduced, native, tmp_path / "x")
    assert not (tmp_path / "x").exists()


def test_viewing_copy_uses_same_sound_and_clock(pair, tmp_path):
    from studio import preview

    movie = pair[1]
    out = tmp_path / "other folder" / "on phone.mp4"
    preview.main(
        [
            str(movie),
            "--out",
            str(out),
            "--width",
            "144",
            "--boost",
            "0",
            "14",
            "1.2",
            "--boost",
            "14",
            "36",
            "1.3",
        ]
    )
    info = read(out.with_suffix(".preview.json"))
    assert info["encoder_zones_inclusive"] == "0,13,b=1.2/14,35,b=1.3"
    assert info["frames"] == 36 and info["dimensions"] == [144, 256]
    assert info["sha256"] == digest(out) and info["source"]["sha256"] == digest(movie)
    assert info["decoded_stereo_f32le"] == preview._audio(movie)
    assert sorted(p.suffix for p in out.parent.iterdir()) == [".json", ".mp4"]
    with pytest.raises(ValueError, match="already exists"):
        preview.make(movie, out, width=144)
    out.unlink()
    with pytest.raises(ValueError, match="already exists"):
        preview.make(movie, out, width=144)
    assert not out.exists()


def test_preview_rejects_changed_master_and_sound(pair, tmp_path, monkeypatch):
    from studio import preview

    movie = pair[0]
    out = tmp_path / "view.mp4"
    with pytest.raises(ValueError, match="smaller width"):
        preview.make(movie, out, width=216)
    with pytest.raises(ValueError, match="smaller width"):
        preview.make(movie, out, width=149)
    with pytest.raises(ValueError, match="kilobits"):
        preview.make(movie, out, width=144, rate=-1)
    real = preview._audio
    monkeypatch.setattr(preview, "_audio", lambda p: {} if p == movie else real(p))
    with pytest.raises(ValueError, match="Decoded sound"):
        preview.make(movie, out, width=144)
    with movie.open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="Movie differs"):
        preview.make(movie, out, width=144)
    assert not out.exists() and not out.with_suffix(".preview.json").exists()


def test_preview_weights_stay_inside_the_cut():
    from studio.preview import _zones

    assert _zones([], 9) == ""
    assert _zones([(0, 1, 1.27), (8, 9, 2)], 9) == "0,0,b=1.27/8,8,b=2"
    for rows in [
        [(-1, 2, 1.3)],
        [(4, 10, 1.2)],
        [(1, 1, 1.2)],
        [(0, 3, 1.2), (2, 4, 1.3)],
        [(0, 2, float("nan"))],
        [(0, 2, 1)],
        [(1, 2, 2.1)],
        [(1.0, 2, 1.5)],
    ]:
        with pytest.raises(ValueError):
            _zones(rows, 9)
