"""Use the captions-only audit on its own terms, without changing the release contract."""

from tempfile import TemporaryDirectory

import pytest

from studio import checked_picture, compare_edits, firstlook, glints, provenance, retention, titles
from studio.project import Episode, digest, fingerprint, read, write


AUDIO = dict(kind="house", sha256="a" * 64, receipt_sha256="b" * 64)


def delivery(ep):
    """Real cut and shot inputs. The tiny movie stands in for an already audited file."""
    movie = ep.path("Example.mp4")
    movie.parent.mkdir(parents=True, exist_ok=True)
    stage = movie.with_suffix(".part")
    stage.write_bytes(b"\0\0\0\x18ftypisom" + ep.name.encode())
    data = provenance.cut_inputs(ep, ep.shots, "captions-only", 200, None, False, 14, AUDIO)
    rows = [
        ["c" * 64, "d" * 64 if shot.locators else None, "approved"]
        for shot in ep.shots
        for _ in range(shot.count)
    ]
    provenance.publish(movie, stage, data, [row[0] for row in rows], {}, rows)
    write(
        movie.with_suffix(".checks.json"),
        dict(
            scope="technical",
            kind="master",
            delivery_verified=False,
            frames_rechecked=False,
            release=None,
            cut_receipt_sha256=None,
            file=movie.name,
            sha256=digest(movie),
            bytes=movie.stat().st_size,
            percentage=100,
            fps=ep.fps,
            decoded_frames=ep.total,
            duration=ep.seconds,
            width=ep.width,
            height=ep.height,
            rate=ep.sr,
            channels=2,
            samples_per_channel=ep.mix_samples,
            codecs="H.264 / AAC",
            primaries="bt709",
            pixel_format="yuv420p",
        ),
    )
    write(
        movie.with_suffix(".picture.json"),
        dict(
            schema="pika-caption-picture-v1",
            episode=ep.name,
            frames=ep.total,
            captions=len(titles.load(ep)),
            movie_sha256=digest(movie),
            cut_sha256=digest(movie.with_suffix(".cut.json")),
            status="pass",
            flags=[],
            method="Expanded BT.709 Y plane against graded source and expected caption on every frame",
            max_upper_third_mae=1.2,
            max_at=42,
            min_contrast=123,
        ),
    )
    return movie


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    movie = delivery(Episode("habakkuk@breath", build_root=tmp_path_factory.mktemp("picture")))
    return {path.name: path.read_bytes() for path in movie.parent.glob("Example.*")}


@pytest.fixture
def film(files, tmp_path, monkeypatch):
    monkeypatch.setattr(provenance, "audio_input", lambda ep: AUDIO)
    with TemporaryDirectory(dir=tmp_path) as folder:
        ep = Episode("habakkuk@breath", build_root=folder)
        movie = ep.path("Example.mp4")
        movie.parent.mkdir(parents=True, exist_ok=True)
        for name, blob in files.items():
            movie.with_name(name).write_bytes(blob)
        yield ep, movie


def expected(movie, *, frames=1440, captions=34):
    return {
        "movie_sha256": digest(movie),
        "cut_sha256": digest(movie.with_suffix(".cut.json")),
        "checks_sha256": digest(movie.with_suffix(".checks.json")),
        "picture_sha256": digest(movie.with_suffix(".picture.json")),
        "frames": frames,
        "captions": captions,
    }


def test_saved_picture_works_after_renaming_without_the_mix(film, tmp_path, monkeypatch):
    ep, movie = film
    other = delivery(Episode("habakkuk@feature", build_root=tmp_path))
    renamed = tmp_path / "Moved.mp4"
    for suffix in (".mp4", ".cut.json", ".checks.json", ".picture.json"):
        movie.with_suffix(suffix).rename(renamed.with_suffix(suffix))
    monkeypatch.setattr(provenance, "audio_input", lambda ep: pytest.fail("needs a local mix"))
    with pytest.raises(ValueError, match="release"):
        compare_edits._checked(renamed)
    data = compare_edits.comparison(renamed, other)
    assert sum(row[2] for row in data["runs"]) == 1393
    assert data["films"][0] == dict(sha256=digest(renamed), frames=ep.total)
    assert "captions-only" not in provenance.RELEASES


def test_retention_binds_the_saved_picture_and_cut(film):
    ep, movie = film
    row = retention.snapshot(movie)
    assert row["mode"] == "captions-only" and row["frames"] == ep.total
    assert row["picture_receipts"] == expected(movie)
    assert len(row["card_spans"]) == 34
    assert row["intervals"][0]["picture"] == "threshold"


def test_opening_labels_the_picture_stage_and_keeps_the_audit_private(film):
    _, movie = film
    row = firstlook.source(movie, "brooklyn")
    assert (row["stage"], row["stop"]) == ("captions-only", 121)
    assert row["picture"] == digest(movie.with_suffix(".picture.json"))
    with pytest.raises(ValueError, match="stage"):
        firstlook.match([row, row | dict(movie="0" * 64, stage="master")])


def test_typeproof_inspects_only_printed_captions_and_all_receipts(film, monkeypatch):
    import numpy as np
    from studio import typeproof

    ep, movie = film
    monkeypatch.setattr(typeproof, "_probe", lambda *_: dict(width=ep.width, height=ep.height))
    frame = np.zeros((320, 180, 3), dtype=np.uint8)
    monkeypatch.setattr(typeproof, "_decode", lambda *_: (frame for _ in range(ep.total)))
    out = ep.path("typeproof.html")
    holds = typeproof.report(ep, movie, out, width=180, require_receipts=True)
    assert len(holds) == 34 and not any(hold.context for hold in holds)
    page = out.read_text()
    assert "Context labels" not in page and "Speech captions" in page
    for key, value in expected(movie).items():
        if key.endswith("sha256"):
            assert value in page


def test_saved_typeproof_does_not_depend_on_an_unprinted_label_or_local_mix(film, monkeypatch):
    import numpy as np
    from studio import style, typeproof

    ep, movie = film
    path = ep.path("style.json")
    write(path, style.STYLE | {"label": {}})
    monkeypatch.setattr(style, "PATH", path)
    monkeypatch.setattr(provenance, "audio_input", lambda ep: pytest.fail("needs a local mix"))
    monkeypatch.setattr(typeproof, "_probe", lambda *_: dict(width=ep.width, height=ep.height))
    frame = np.zeros((320, 180, 3), dtype=np.uint8)
    monkeypatch.setattr(typeproof, "_decode", lambda *_: (frame for _ in range(ep.total)))
    out = ep.path("typeproof.html")
    typeproof.report(ep, movie, out, width=180)
    assert "Saved receipts checked" in out.read_text()
    write(path, style.STYLE | {"caption": {}})
    with pytest.raises(ValueError, match="style changed"):
        typeproof.report(ep, movie, out, width=180)


@pytest.mark.parametrize(
    "update",
    [
        {"scope": "release"},
        {"delivery_verified": True},
        {"release": "captions-only"},
        {"kind": "preview"},
        {"frames_rechecked": True},
        {"cut_receipt_sha256": "a" * 64},
        {"percentage": 50},
        {"percentage": 100.0},
        {"rate": 44100},
        {"channels": 1},
        {"samples_per_channel": 2880001},
        {"samples_per_channel": 2880000.0},
        {"fps": 25},
        {"decoded_frames": 1439},
        {"duration": 59.999},
        {"bytes": 10},
        {"width": 1080.0},
        {"height": 3840},
        {"primaries": "bt470bg"},
        {"pixel_format": "yuv444p"},
        {"codecs": "H.265 / AAC"},
        {"sha256": "0" * 64},
    ],
)
def test_technical_report_is_for_the_same_hd_picture(film, update):
    _, movie = film
    path = movie.with_suffix(".checks.json")
    write(path, read(path) | update)
    with pytest.raises(ValueError):
        checked_picture.snapshot(movie)


@pytest.mark.parametrize(
    "update",
    [
        {"schema": "other"},
        {"episode": "habakkuk@feature"},
        {"status": "review"},
        {"flags": [dict(frame=7)]},
        {"frames": 1393},
        {"frames": 1440.0},
        {"captions": True},
        {"captions": 0},
        {"captions": 1441},
        {"movie_sha256": "f" * 64},
        {"cut_sha256": "e" * 64},
        {"max_at": 1440},
        {"max_upper_third_mae": 4.0},
        {"min_contrast": 59},
        {"min_contrast": float("nan")},
    ],
)
def test_picture_summary_must_be_consistent_with_an_unflagged_pass(film, update):
    _, movie = film
    path = movie.with_suffix(".picture.json")
    write(path, read(path) | update)
    with pytest.raises(ValueError, match="picture"):
        checked_picture.snapshot(movie)


def reseal(movie, change):
    path = movie.with_suffix(".cut.json")
    cut = read(path)
    del cut["receipt_sha256"]
    change(cut)
    write(path, cut | dict(receipt_sha256=fingerprint(cut)))
    report = movie.with_suffix(".picture.json")
    write(report, read(report) | dict(cut_sha256=digest(path)))


@pytest.mark.parametrize(
    "change",
    [
        lambda cut: cut["inputs"].update(graphics=True),
        lambda cut: cut["inputs"].update(captions=1),
        lambda cut: cut["inputs"].update(captions_sha256=None),
        lambda cut: cut["inputs"].update(font_sha256=None),
        lambda cut: cut["inputs"].update(native=True),
        lambda cut: cut["inputs"].update(scale=99),
        lambda cut: cut["inputs"].update(crf=50),
        lambda cut: cut["inputs"].update(samples_override=1),
        lambda cut: cut["inputs"]["shots"][0].update(samples=0),
        lambda cut: cut["inputs"]["shots"][0].update(source_in=-1),
        lambda cut: cut["inputs"]["audio"].update(kind="external"),
        lambda cut: cut["inputs"]["audio"].update(receipt_sha256="absent"),
        lambda cut: cut.update(projections_sha256="e" * 64),
        lambda cut: cut["source_frames"][0].__setitem__(2, "pending"),
        lambda cut: cut["source_frames"].pop(),
    ],
)
def test_resealed_cut_cannot_hide_missing_approvals_or_wrong_layers(film, change):
    _, movie = film
    reseal(movie, change)
    with pytest.raises(ValueError):
        checked_picture.snapshot(movie)


@pytest.mark.parametrize("name", ["cut", "checks", "picture"])
def test_malformed_sidecars_fail_cleanly(film, name):
    _, movie = film
    path = movie.with_suffix(f".{name}.json")
    write(path, {})
    with pytest.raises(ValueError):
        checked_picture.snapshot(movie)


def test_separate_picture_is_mandatory_and_bound_to_cut_bytes(film):
    _, movie = film
    checked_picture.snapshot(movie)
    cut = movie.with_suffix(".cut.json")
    cut.write_bytes(cut.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="picture"):
        checked_picture.snapshot(movie)
    movie.with_suffix(".picture.json").unlink()
    with pytest.raises(ValueError, match="picture"):
        checked_picture.snapshot(movie)


def test_current_source_checks_beyond_the_offline_snapshot(film, monkeypatch):
    ep, movie = film
    assert checked_picture.snapshot(movie, ep=ep) == expected(movie)
    monkeypatch.setattr(provenance, "audio_input", lambda ep: AUDIO | {"sha256": "c" * 64})
    with pytest.raises(ValueError, match="house mix"):
        checked_picture.snapshot(movie, ep=ep)
    assert checked_picture.snapshot(movie) == expected(movie)


def test_exact_count_checked_when_local_captions_are_available(film):
    ep, movie = film
    path = movie.with_suffix(".picture.json")
    write(path, read(path) | {"captions": 33})
    with pytest.raises(ValueError, match="caption count"):
        checked_picture.snapshot(movie, ep=ep)
    with pytest.raises(ValueError, match="caption count"):
        retention.snapshot(movie)


@pytest.mark.parametrize("sidecar", [".checks.json", ".picture.json"])
def test_retention_does_not_accept_a_new_report_during_decode(film, monkeypatch, sidecar):
    ep, movie = film
    path = movie.with_suffix(sidecar)

    def decoded(*_):
        path.write_bytes(path.read_bytes() + b"\n")
        return {}

    monkeypatch.setattr(retention, "pictures", decoded)
    out = ep.path("retention.html")
    with pytest.raises(ValueError, match="changed during extraction"):
        retention.export(movie, out)
    assert not out.exists()


@pytest.mark.parametrize("part", [".mp4", ".cut.json", ".checks.json", ".picture.json"])
def test_comparison_rechecks_first_input_after_second(film, tmp_path, monkeypatch, part):
    ep, first = film
    second = delivery(Episode("habakkuk@feature", build_root=tmp_path))
    original = compare_edits._checked

    def inspect(movie, **kwargs):
        data = original(movie, **kwargs)
        if movie == second:
            path = first.with_suffix(part)
            path.write_bytes(path.read_bytes() + b"\n")
        return data

    monkeypatch.setattr(compare_edits, "_checked", inspect)
    out = ep.path("compare.html")
    out.write_text("prior")
    with pytest.raises(ValueError, match="changed"):
        compare_edits.export(first, second, out)
    assert out.read_text() == "prior"


@pytest.mark.parametrize("name", ["cut", "checks", "picture"])
def test_no_silent_downgrade_to_unbound_typeproof(film, monkeypatch, name):
    from studio import typeproof

    ep, movie = film
    monkeypatch.setattr(typeproof, "_probe", lambda *_: dict(width=ep.width, height=ep.height))
    monkeypatch.setattr(typeproof, "_decode", lambda *_: pytest.fail("unexpected decode"))
    movie.with_suffix(f".{name}.json").unlink()
    with pytest.raises((ValueError, FileNotFoundError)):
        typeproof.report(ep, movie, ep.path("type.html"))


@pytest.mark.parametrize("name", ["checks", "picture", "mix"])
def test_typeproof_rechecks_master_inputs_before_replacing_a_report(film, monkeypatch, name):
    import numpy as np
    from studio import typeproof

    ep, movie = film
    monkeypatch.setattr(typeproof, "_probe", lambda *_: dict(width=ep.width, height=ep.height))

    def decode(*_):
        frame = np.zeros((320, 180, 3), dtype=np.uint8)
        yield from (frame for _ in range(ep.total))
        if name == "mix":
            monkeypatch.setattr(provenance, "audio_input", lambda ep: AUDIO | {"sha256": "f" * 64})
        else:
            report = movie.with_suffix(f".{name}.json")
            report.write_bytes(report.read_bytes() + b"\n")

    monkeypatch.setattr(typeproof, "_decode", decode)
    out = ep.path("type.html")
    out.write_text(typeproof.MARKER + " previous")
    with pytest.raises(ValueError, match="changed"):
        typeproof.report(ep, movie, out, width=180, require_receipts=True)
    assert out.read_text() == typeproof.MARKER + " previous"


def test_original_input_validation_checks_projection_ownership(film):
    ep, movie = film
    position = next(s.start for s in ep.shots if s.locators)
    reseal(movie, lambda cut: cut["source_frames"][position].__setitem__(1, None))
    with pytest.raises(ValueError, match="projection"):
        checked_picture.snapshot(movie, ep=ep)


@pytest.mark.parametrize(
    "edit",
    [
        dict(style={}),
        dict(style={"caption": "d" * 64, "label": "e" * 64}),
        dict(claims_sha256="old"),
        dict(edit_sha256=None),
        dict(engine={}),
        dict(engine={"titles.py": "old"}),
    ],
)
def test_audited_caption_source_metadata_has_one_type_role_and_content_hashes(film, edit):
    _, movie = film
    reseal(movie, lambda cut: cut["inputs"].update(edit))
    with pytest.raises(ValueError):
        checked_picture.snapshot(movie)


def test_before_and_through_openings_keep_their_own_picture_digests(film, tmp_path):
    _, movie = film
    other = delivery(Episode("habakkuk@feature", build_root=tmp_path))
    for schema, args in (
        (firstlook.KEY, {"before": "brooklyn"}),
        (firstlook.THROUGH_KEY, {"through": "island"}),
    ):
        clips = {fingerprint(n): firstlook.source(p, **args) for n, p in enumerate((movie, other))}

        def private_key():
            template = fingerprint("test")
            data = dict(
                schema=schema,
                study=firstlook.bind(clips, template),
                template=template,
                clips=clips,
                page=fingerprint("decisions"),
            )
            return data | {"receipt_sha256": fingerprint(data)}

        firstlook.check_key(private_key())
        assert {item["stop"] for item in clips.values()} == {118, 121}
        for clip in clips.values():
            clip.update(width=270, height=480)
        with pytest.raises(ValueError, match="metadata"):
            firstlook.check_key(private_key())
        for clip in clips.values():
            clip.update(width=1080, height=1920)
        del clips[fingerprint(0)]["picture"]
        with pytest.raises(ValueError, match="metadata"):
            firstlook.check_key(private_key())


@pytest.fixture
def glint_master(film):
    from studio.motion_audit import MotionAudit

    ep, movie = film
    report = movie.with_suffix(".checks.json")
    cuts = [
        dict(frame=n, mark=mark, shot=next(s.id for s in ep.shots if s.start <= n < s.end))
        for n, mark in sorted(MotionAudit(ep).cuts.items())
    ]
    motion = dict(frames=ep.total, fps=ep.fps, authored_cuts=cuts)
    write(report, read(report) | {"motion": motion})
    return movie


def test_glints_keeps_the_camera_change_and_the_saved_audit(glint_master, monkeypatch):
    monkeypatch.setattr(provenance, "audio_input", lambda ep: pytest.fail("needs a local mix"))
    info = glints._checked(glint_master)
    assert info["picture_receipts"] == expected(glint_master)
    assert info["mode"] == "captions-only"
    page = glints.html(info | dict(results=[], window=32), [])
    assert info["picture_receipts"]["picture_sha256"] in page
    assert len(info["sections"]) == 20
    assert sum(s["end"] - s["start"] - 2 for s in info["sections"]) == 1400
    assert [s for s in info["sections"] if s["shot"] == "pulp"] == [
        dict(shot="pulp", start=428, end=487, source_in=0),
        dict(shot="pulp", start=487, end=546, source_in=59),
    ]


@pytest.mark.parametrize(
    "change",
    [
        lambda report: report.pop("motion"),
        lambda report: report.update(kind="preview"),
        lambda report: report["motion"].update(frames=1393),
        lambda report: report["motion"].update(fps=30),
        lambda report: report["motion"].pop("authored_cuts"),
        lambda report: report["motion"]["authored_cuts"].pop(0),
        lambda report: report["motion"]["authored_cuts"][0].update(shot="late"),
        lambda report: report["motion"]["authored_cuts"][0].update(frame=True),
        lambda report: report["motion"]["authored_cuts"][6].update(mark="roof_top"),
        lambda report: report["motion"]["authored_cuts"].append(
            dict(frame=3, shot="threshold", mark="macro")
        ),
    ],
)
def test_glints_rejects_an_inconsistent_motion_report(glint_master, change):
    checks = glint_master.with_suffix(".checks.json")
    report = read(checks)
    change(report)
    write(checks, report)
    with pytest.raises(ValueError, match="motion|technical"):
        glints._checked(glint_master)


def test_glints_needs_the_picture_report(glint_master):
    glint_master.with_suffix(".picture.json").unlink()
    with pytest.raises(ValueError, match="picture"):
        glints._checked(glint_master)


def test_glints_cli_explains_a_missing_picture_report(glint_master, monkeypatch, capsys):
    import sys

    glint_master.with_suffix(".picture.json").unlink()
    out = glint_master.with_name("inspection.html")
    monkeypatch.setattr(sys, "argv", ["glints", str(glint_master), "--out", str(out)])
    monkeypatch.setattr(glints.cv2, "setNumThreads", lambda _: None)
    with pytest.raises(SystemExit) as stop:
        glints.main()
    assert stop.value.code == 2 and "Missing captions-only picture report" in capsys.readouterr().err
    assert not out.exists() and not out.with_suffix(".json").exists()


@pytest.mark.parametrize("suffix", [".cut.json", ".checks.json", ".picture.json", ".mp4"])
def test_glints_rechecks_the_whole_set_before_writing_either_file(glint_master, monkeypatch, suffix):
    def assemble(*_):
        path = glint_master.with_suffix(suffix)
        path.write_bytes(path.read_bytes() + b"\n")
        return "<p>Old inspection</p>"

    monkeypatch.setattr(glints, "scan", lambda p: (glints._checked(p), []))
    monkeypatch.setattr(glints, "html", assemble)
    target = glint_master.with_name("inspection.html")
    with pytest.raises(ValueError, match="changed"):
        glints.export(glint_master, target)
    assert not target.exists() and not target.with_suffix(".json").exists()


def test_pin_handoff_tracks_the_source_and_receipts_of_both_cuts(film, tmp_path, monkeypatch):
    import json
    from test_pin_handoff import sample
    from studio import pin_handoff

    _, movie = film
    other = delivery(Episode("habakkuk@feature", build_root=tmp_path))
    monkeypatch.setattr(provenance, "audio_input", lambda ep: pytest.fail("needs a local mix"))
    a, b = map(pin_handoff.film, (movie, other))
    notes = json.dumps(sample(movie, [121, 124])).encode()
    report = pin_handoff.handoff(notes, a, b)
    assert report["original"]["picture_receipts"] == expected(movie)
    assert report["against"]["picture_receipts"] == expected(other, frames=1393, captions=33)
    trimmed, shared = report["notes"]
    assert trimmed["state"] == "trimmed" and trimmed["against"] is None
    assert shared["state"] == "same" and shared["against"]["frame"] == 118
    assert shared["original"]["shot"] == "brooklyn" and shared["original"]["render"] == 4
    assert shared["note"]["pin"] == dict(x=0.41, y=0.23)
    assert str(tmp_path) not in json.dumps(report)


@pytest.mark.parametrize(
    "suffix,update,reason",
    [
        (".picture.json", dict(status="review"), "picture"),
        (".picture.json", dict(movie_sha256="0" * 64), "picture"),
        (".checks.json", dict(kind="preview"), "technical"),
    ],
)
def test_pin_handoff_needs_the_right_checks_for_the_selected_movie(film, suffix, update, reason):
    from studio import pin_handoff

    _, movie = film
    path = movie.with_suffix(suffix)
    write(path, read(path) | update)
    with pytest.raises(ValueError, match=reason):
        pin_handoff.film(movie)


@pytest.mark.parametrize(
    "which,suffix",
    [(0, ".picture.json"), (1, ".picture.json"), (0, ".cut.json"), (1, ".checks.json"), (0, ".mp4")],
)
def test_pin_handoff_rechecks_both_sources_before_publication(
    film, tmp_path, monkeypatch, which, suffix
):
    from test_pin_handoff import sample
    from studio import pin_handoff

    _, movie = film
    other = delivery(Episode("habakkuk@feature", build_root=tmp_path))
    review, target = tmp_path / "notes.json", tmp_path / "handoff"
    write(review, sample(movie, [124]))

    def pictures(path, frames):
        if path == other:
            changed = (movie, other)[which].with_suffix(suffix)
            changed.write_bytes(changed.read_bytes() + b"\n")
        return {s["frame"]: "fixture" for s in frames}

    monkeypatch.setattr(pin_handoff, "pictures", pictures)
    with pytest.raises(ValueError, match="changed"):
        pin_handoff.run(review, movie, target, other)
    assert not target.exists()


@pytest.mark.parametrize("method", [None, "Verified one thumbnail only"])
def test_caption_method_declares_every_frame(film, method):
    _, movie = film
    path = movie.with_suffix(".picture.json")
    data = read(path)
    if method is None:
        data.pop("method")
    else:
        data["method"] = method
    write(path, data)
    with pytest.raises(ValueError, match="picture"):
        checked_picture.snapshot(movie)


@pytest.mark.parametrize("kind", ["cut", "picture", "checks"])
def test_duplicate_report_keys_are_ambiguous(film, kind):
    _, movie = film
    path = movie.with_suffix(f".{kind}.json")
    key = next(iter(read(path)))
    path.write_text(path.read_text().replace("{", '{"' + key + '":null,', 1))
    with pytest.raises(ValueError, match="Duplicate"):
        checked_picture.snapshot(movie)
