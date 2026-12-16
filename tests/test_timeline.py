"""Editorial transfer, including a real saved and moved VSE project when opted in."""

import json
import os
from pathlib import Path
import zipfile

import cv2
import numpy as np
from PIL import Image
import pytest
import soundfile as sf

from studio import archive, provenance, timeline, titles
from studio.project import Episode, digest, ff, write


@pytest.mark.parametrize("background", [(0, 0, 0), (242, 229, 191), (38, 67, 126)])
def test_transparent_artwork_matches_film(tmp_path, background):
    words = "The carrier was\nnever built."
    card = tmp_path / "card.png"
    timeline.caption_image(words, card)
    rgba = Image.open(card)
    assert rgba.mode == "RGBA" and rgba.size == (1080, 1920)
    frame = Image.new("RGBA", rgba.size, background + (255,))
    reference = cv2.cvtColor(np.asarray(frame), cv2.COLOR_RGBA2BGR)
    titles.burn(reference, words)
    printed = cv2.cvtColor(np.asarray(Image.alpha_composite(frame, rgba)), cv2.COLOR_RGBA2BGR)
    assert cv2.absdiff(reference, printed).max() <= 1


@pytest.mark.parametrize(
    "failure", ["shift", "missing", "mono", "wrong_rate", "excess", "short", "extra_route", "nan", None]
)
def test_unity_mix_keeps_first_and_last_sample(tmp_path, failure):
    (tmp_path / "Sound").mkdir()
    x = np.zeros((2000, 2), np.float32)
    x[0, 0] = 0.5
    y = x[::-1, ::-1].copy() * 0.25
    plan = dict(frames=1, rate=48000, fps=24, stems=["voice", "clock"])
    for k, signal in zip(plan["stems"], (x, y), strict=True):
        sf.write(tmp_path / "Sound" / f"{k}.wav", signal, 48000, subtype="FLOAT")
    mix = x + y
    sr = 48000
    if failure == "shift":
        mix = np.roll(mix, 1, axis=0)
    if failure == "missing":
        mix = x
    if failure == "mono":
        mix = mix[:, 0]
    if failure == "wrong_rate":
        sr = 44100
    if failure == "short":
        mix = mix[:-1]
    if failure == "extra_route":
        mix *= 2
    if failure == "nan":
        mix[17, 1] = np.nan
    if failure in ("excess", None):
        mix = np.pad(mix, ((0, 257 if failure else 256), (0, 0)))
    sf.write(tmp_path / "Play.wav", mix, sr, subtype="FLOAT")
    if failure:
        with pytest.raises(ValueError):
            timeline.check_audio(tmp_path, tmp_path, plan)
    else:
        checked = timeline.check_audio(tmp_path, tmp_path, plan)
        assert checked["compared_per_channel"] == 2000
        assert checked["trailing_samples"] == 256
        assert checked["peak_24bit_steps"] == 0


def test_no_replacement_or_unchecked_master(tmp_path):
    ep = Episode("greenwich")
    target = tmp_path / "invitation.zip"
    movie = tmp_path / "no.mp4"
    with pytest.raises(ValueError, match="Choose an MP4"):
        timeline.export(ep, movie, target)
    assert not target.exists()
    target.write_bytes(b"Previous cut")
    with pytest.raises(ValueError, match="new ZIP"):
        timeline.export(ep, movie, target)
    assert target.read_bytes() == b"Previous cut"
    link = tmp_path / "alias.zip"
    link.symlink_to(tmp_path / "missing.zip")
    with pytest.raises(ValueError, match="new ZIP"):
        timeline.export(ep, movie, link)
    with pytest.raises(ValueError, match="edit's build directory"):
        timeline.export(Episode("habakkuk@feature", build_root=tmp_path), movie, tmp_path / "other.zip")


def test_drift_during_packaging(tmp_path):
    source = tmp_path / "new.wav"
    source.write_bytes(b"before")
    plan = {"sha256": {"Sound/new.wav": digest(source)}}
    source.write_bytes(b"after")
    with pytest.raises(ValueError, match="Changed input"):
        timeline.stage(tmp_path / "stage", plan, {"Sound/new.wav": source})


def stub_pair(monkeypatch, tmp_path):
    """Use real cut clocks and plate inputs. Isolate release validation tested separately."""
    movie = tmp_path / "Movie.mp4"
    picture = tmp_path / "Movie-graphics.mp4"
    movie.write_bytes(b"receipt fixture")
    picture.write_bytes(b"graphics")
    sound = tmp_path / "dialogue.wav"
    sound.write_bytes(b"track")
    stamp = tmp_path / "master.json"
    stamp.write_bytes(b"{}")
    monkeypatch.setattr(timeline.compare_edits, "_checked", lambda p: None)
    monkeypatch.setattr(timeline.caption_parity, "_release_pair", lambda ep, paths, size: None)
    monkeypatch.setattr(archive, "stems", lambda ep: {"master.json": stamp, "dialogue.wav": sound})
    return movie, picture, sound


@pytest.mark.parametrize("name", ["greenwich", "habakkuk@short", "habakkuk@feature"])
def test_picker_preserves_trimmed_scene_coordinates(tmp_path, monkeypatch, name):
    ep = Episode(name)
    movie, pic, wav = stub_pair(monkeypatch, tmp_path)
    plan, files = timeline.sources(ep, movie)
    assert files["Picture.mp4"] == pic and files["Sound/dialogue.wav"] == wav
    assert plan["picture_mode"] == "graphics-only" and "graphics movie" in timeline.guide(plan)
    assert plan["frames"] == ep.total and plan["sha256"]["Picture.mp4"] == digest(pic)
    for s, row in zip(ep.shots, plan["shots"], strict=True):
        assert row["first_blender_frame"] == ep.take(s)[1] + 1
        assert row["last_blender_frame"] == ep.take(s)[1] + s.count
        assert {s.start, s.end - 1}.issubset(plan["probes"])
    for c in titles.load(ep):
        assert (c.start + c.end - 1) // 2 in plan["probes"]
    assert set(plan["text_probes"]).issubset(plan["probes"])
    if name == "habakkuk@feature":
        assert set(plan["archives"]) == {"brooklyn"}
        entry = plan["archives"]["brooklyn"]
        assert entry["record"]["identifier"] == "80-G-2411"
        assert entry["catalogue"] == ep.sources["references"]["brooklyn"]["url"]
        assert entry["catalogue"] in timeline.guide(plan)
        assert entry["record"]["credit"] in timeline.guide(plan)
        assert all(p.name != Path(entry["record"]["file"]).name for p in files.values())
    else:
        assert plan["archives"] == {}
        assert "## Archive material" not in timeline.guide(plan)


def clean_pair(ep, tmp_path, monkeypatch, change=None):
    """Build genuine cut receipts with stand-ins for encoded video and the house mix."""
    audio = dict(kind="house", sha256="a" * 64, receipt_sha256="b" * 64)
    monkeypatch.setattr(provenance, "audio_input", lambda ep: audio)
    monkeypatch.setattr(timeline.sizes, "_audio", lambda p: "same" if change != "sound" else p.name)
    sound = tmp_path / "dialogue.wav"
    sound.write_bytes(b"track")
    stamp = tmp_path / "master.json"
    stamp.write_bytes(b"{}")
    monkeypatch.setattr(archive, "stems", lambda ep: {"master.json": stamp, "dialogue.wav": sound})
    movie = tmp_path / "Final.mp4"
    picture = tmp_path / "Final-clean.mp4"
    for file, mode in ((movie, "captions-only"), (picture, "clean")):
        stage = tmp_path / "encode.mp4"
        stage.write_bytes(mode.encode())
        crf = 15 if file == picture and change == "crf" else 14
        inputs = provenance.cut_inputs(ep, ep.shots, mode, 200, None, False, crf, audio)
        frame_hash = "d" * 64 if file == picture and change == "frames" else "c" * 64
        status = "approved" if file == picture and change == "approval" else "rendered"
        rows = [
            [frame_hash, "e" * 64 if shot.locators else None, status]
            for shot in ep.shots
            for _ in range(shot.count)
        ]
        provenance.publish(file, stage, inputs, [frame_hash] * ep.total, {}, rows)
        cut_hash = digest(file.with_suffix(".cut.json"))
        checks = dict(
            kind="master",
            sha256=digest(file),
            bytes=file.stat().st_size,
            decoded_frames=ep.total,
            fps=ep.fps,
            duration=ep.seconds,
            width=ep.width,
            height=ep.height,
            rate=ep.sr,
            samples_per_channel=ep.mix_samples,
        )
        if file == movie:
            checks.update(scope="technical")
            if change == "checks":
                checks["sha256"] = "0" * 64
            audit = dict(
                schema="pika-caption-picture-v1",
                episode=ep.name,
                status="review" if change == "review" else "pass",
                flags=[],
                frames=ep.total,
                captions=len(titles.load(ep)),
                cut_sha256="0" * 64 if change == "stale" else cut_hash,
                movie_sha256=digest(file),
            )
            write(file.with_suffix(".picture.json"), audit)
        else:
            checks.update(
                scope="release",
                delivery_verified=change != "unchecked",
                release="clean",
                cut_receipt_sha256=cut_hash,
            )
        write(file.with_suffix(".checks.json"), checks)
    return movie, picture


def test_final_edit_has_a_clean_picture_and_separate_captions(tmp_path, monkeypatch):
    ep = Episode("habakkuk@breath")
    movie, clean = clean_pair(ep, tmp_path, monkeypatch)
    with pytest.raises(ValueError, match="verify --release"):
        timeline.sources(ep, movie)
    plan, files = timeline.sources(ep, movie, captions_only=True)
    assert files["Picture.mp4"] == clean
    assert plan["picture_mode"] == "clean"
    assert len(plan["captions"]) == 34 and plan["frames"] == 1440
    assert "clean movie without captions" in timeline.guide(plan)
    assert plan["archives"]["brooklyn"]["record"]["identifier"] == "80-G-2411"


@pytest.mark.parametrize(
    "change, error",
    [
        ("review", "studio.caption_delivery"),
        ("stale", "studio.caption_delivery"),
        ("checks", "technical checks"),
        ("unchecked", "verify --release"),
        ("crf", "matched source"),
        ("frames", "matched source"),
        ("approval", "matched source"),
        ("sound", "Different decoded sound"),
    ],
)
def test_reject_unmatched_clean_pair(tmp_path, monkeypatch, change, error):
    ep = Episode("greenwich")
    movie, _ = clean_pair(ep, tmp_path, monkeypatch, change)
    with pytest.raises(ValueError, match=error):
        timeline.sources(ep, movie, captions_only=True)


def test_editorial_use_includes_source_note_without_original(tmp_path, monkeypatch):
    ep = Episode("habakkuk@feature")
    ep.sources["archives"]["brooklyn"]["use"] = "film_only"
    movie, _, _ = stub_pair(monkeypatch, tmp_path)
    plan, files = timeline.sources(ep, movie)
    # Only one card is needed here to exercise staging.
    plan["captions"] = plan["captions"][:1]
    folder = tmp_path / "staged"
    timeline.stage(folder, plan, files)
    record = json.loads((folder / "Picture/Records/brooklyn.json").read_bytes())
    assert record == plan["archives"]["brooklyn"]
    assert record["record"]["use"] == "film_only"
    assert not list(folder.rglob("*.jpg"))
    ep.sources["archives"]["brooklyn"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Archive source changed"):
        timeline.sources(ep, movie)


@pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="Opt in to Blender round trip")
def test_edit_opens_after_move_with_stems_and_two_caption_modes(tmp_path, monkeypatch):
    ep = Episode("greenwich")
    movie, pic, wav = stub_pair(monkeypatch, tmp_path)
    ff(
        "-f",
        "lavfi",
        "-i",
        "testsrc2=s=1080x1920:r=24:d=1",
        "-c:v",
        "libx264",
        "-threads",
        "2",
        "-preset",
        "ultrafast",
        "-crf",
        "17",
        pic,
    )
    t = np.arange(48000) / 48000
    sf.write(
        wav,
        0.125 * np.column_stack([np.sin(2 * np.pi * t * 440), np.sin(2 * np.pi * t * 330)]),
        48000,
        subtype="FLOAT",
    )
    plan, files = timeline.sources(ep, movie)
    plan.update(
        frames=24,
        probes=[0, 5, 11, 12, 17, 23],
        text_probes=[5, 17],
        shots=[
            dict(shot="a" * 68, kind="archive", start=0, end=12),
            dict(shot="b", kind="proposal", start=12, end=24),
        ],
        captions=[
            dict(text="On the water\nat dawn.", start=0, end=12),
            dict(text="The plan?", start=12, end=24),
        ],
    )
    monkeypatch.setattr(timeline, "sources", lambda ep, movie, *, captions_only: (plan, files))
    result = timeline.export(ep, movie, tmp_path / "new film.zip")
    members = archive.inspect_archive(result)
    assert members["Picture.mp4"] == digest(pic)
    with zipfile.ZipFile(result) as z:
        playback = json.loads(z.read("Playback.json"))
        assert playback["markers"] == 2 and playback["strips"] == 8
        assert playback["blend_sha256"] == members["Edit.blend"]
        assert str(Path(tmp_path)).encode() not in z.read("Edit.blend")
        assert playback["graphics"] == plan["probes"] and playback["live"] == plan["text_probes"]
        assert playback["sound"]["compared_per_channel"] == 48000
        assert playback["sound"]["peak_24bit_steps"] <= 4
        assert b"00:00:00,500 --> 00:00:01,000" in z.read("Captions.srt")
