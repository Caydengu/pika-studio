"""A one-second two-shot conform, including a real projected measurement and stereo track."""

from dataclasses import asdict
from fractions import Fraction
import subprocess
import os
import shutil

import numpy as np
from PIL import Image
import pytest
import soundfile as sf

from studio import project, renderer, titles
from studio.__main__ import parser
from studio.finish import cut
from studio.project import Episode, Shot, digest, read, write
from studio.provenance import check_release, default_movie
from studio.sound import mix_inputs
from studio.verify import verify


def plates(ep, scale=100, samples=None):
    from studio.frame_manifest import approve_existing

    for shot in ep.shots:
        dest = renderer.folder(ep, shot, scale, samples)
        dest.mkdir(parents=True, exist_ok=True)
        for n in shot.frames("all"):
            path = dest / f"{n:04d}.png"
            Image.new("RGB", ep.size(scale), (n + shot.start + 40, 65, 84)).save(path)
            if shot.locators:
                write(
                    path.with_suffix(".projection.json"),
                    dict(
                        frame=n,
                        shot=shot.id,
                        sha256=digest(path),
                        points={"a": [0.16, 0.2, 10], "b": [0.64, 0.25, 11]},
                    ),
                )
        write(dest / "recipe.json", renderer.recipe(ep, shot, scale, samples))
        approve_existing(ep, shot, scale, samples)


@pytest.fixture
def ep(tmp_path, monkeypatch):
    if not all(shutil.which(os.environ.get(cmd.upper(), cmd)) for cmd in ("ffmpeg", "ffprobe")):
        pytest.skip("Requires FFmpeg and FFprobe")
    home = tmp_path / "episodes/fixture"
    (home / "scenes").mkdir(parents=True)
    (home / "scenes/scene.py").write_text("# tiny fixture")
    driver = tmp_path / "blender.py"
    driver.write_text("# fixture")
    monkeypatch.setattr(project, "ROOT", tmp_path)
    monkeypatch.setattr(renderer, "ROOT", tmp_path)
    monkeypatch.setattr(renderer, "DRIVER", driver)
    shots = [
        Shot(
            "one", "scene", 0, 16, "Ruler", "proposal", [], 2, locators={"a": [0, 0, 0], "b": [1, 0, 0]}
        ),
        Shot("two", "scene", 16, 24, "Sample", "illustration", [], 3),
    ]
    write(
        home / "episode.json",
        dict(
            title="Tiny",
            fps=24,
            audio_rate=48000,
            frames=24,
            size=[108, 192],
            events={},
            mix={},
            shots=[asdict(s) for s in shots],
            measurements=[dict(shot="one", a="a", b="b", metres=1, start=0, full=3, end=16)],
            narration=[dict(id="line", claims=["one"], text="Tiny")],
        ),
    )
    write(
        home / "source/claims.json",
        dict(
            claims=dict(one=dict(basis="Test", sources=["ref"])),
            references=dict(ref=dict(url="https://example.org", locator="1")),
        ),
    )
    write(home / "edit/captions.json", [[0, 24, "Tiny"]])
    episode = Episode("fixture")
    path = episode.path("audio/master.wav")
    path.parent.mkdir(parents=True)
    wave = np.sin(2 * np.pi * 440 * np.arange(episode.mix_samples) / episode.sr) * 0.17
    sf.write(path, np.stack([wave, wave], axis=1), episode.sr)
    write(
        path.with_suffix(".json"), dict(inputs=mix_inputs(episode), hashes={"master.wav": digest(path)})
    )
    plates(episode)
    return episode


@pytest.mark.parametrize(
    ("mode", "options"),
    [("captioned", {}), ("clean", dict(clean=True)), ("graphics-only", dict(graphics_only=True))],
)
def test_delivery_and_cold_checkout(ep, mode, options):
    movie = cut(ep, ep.shots, 100, None, **options)
    receipt = movie.with_suffix(".cut.json")
    data = read(receipt)
    assert data["png_sha256"] == [digest(path) for path in renderer.sequence(ep)]
    assert [s["samples"] for s in data["inputs"]["shots"]] == [2, 3]
    result = verify(ep, movie, release=mode, check_frames=True)
    assert result["delivery_verified"] and result["scope"] == "release" and result["frames_rechecked"]
    assert result["cut_receipt_sha256"] == digest(receipt)
    assert result["sha256"] == data["movie_sha256"] == digest(movie)
    shutil.rmtree(ep.path("frames"))
    assert check_release(ep, movie, mode, ep.size(100)) == digest(movie)
    with pytest.raises(ValueError, match="Missing or damaged"):
        verify(ep, movie, release=mode, check_frames=True)
    assert not movie.with_suffix(".checks.json").exists()


def test_drift(ep, monkeypatch):
    movie = cut(ep, ep.shots, 100, None)

    def reject(message):
        with pytest.raises(ValueError, match=message):
            verify(ep, movie, release="captioned")

    with pytest.raises(ValueError, match="Expected clean"):
        verify(ep, movie, release="clean")
    with pytest.raises(ValueError, match="proof"):
        verify(ep, movie, release="captioned", proof_scale=50)
    with pytest.raises(ValueError, match="dimensions"):
        verify(ep, movie, release="captioned", uhd=True)
    for path, message in [
        (ep.home / "episode.json", "episode_file"),
        (ep.home / "edit/captions.json", "captions_sha256"),
        (ep.home / "source/claims.json", "claims_sha256"),
        (ep.home / "scenes/scene.py", "shots"),
        (ep.path("audio/master.json"), "audio"),
        (ep.path("audio/master.wav"), "Master bytes"),
        (movie, "Movie bytes"),
    ]:
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        reject(message)
        path.write_bytes(original)
    ep.data["measurements"][0]["full"] += 1
    reject("edit_sha256")
    ep.data["measurements"][0]["full"] -= 1
    with monkeypatch.context() as patch:
        patch.setattr(titles, "FACE", ep.home / "episode.json")
        reject("font_sha256")
    ep.variant = "alternate"
    reject("variant")
    ep.variant = None
    write(ep.home / "voice/edits.json", [])
    reject("mix again")


def test_frame_and_projection_drift(ep):
    movie = cut(ep, ep.shots, 100, None)
    paths = renderer.sequence(ep)
    sidecar = paths[2].with_suffix(".projection.json")
    record = read(sidecar)
    record["points"]["a"][0] += 0.01
    write(sidecar, record)
    with pytest.raises(ValueError, match="Projected graphics"):
        verify(ep, movie, release="captioned", check_frames=True)
    paths[-1].write_bytes(paths[-2].read_bytes())
    with pytest.raises(ValueError, match="PNG changed"):
        verify(ep, movie, release="captioned", check_frames=True)


def test_proofs_do_not_overwrite_releases(ep):
    master = cut(ep, ep.shots, 100, None)
    verify(ep, master, release="captioned")
    checks = master.with_suffix(".checks.json")
    before = digest(checks)
    plates(ep, 50)
    plates(ep, 100, 2)
    for shots, scale, samples, options, reason in [
        (ep.shots, 100, 2, {}, "sample budget"),
        (ep.shots, 50, None, {}, "source renders"),
        (ep.shots[:1], 100, None, {}, "timeline"),
        (ep.shots, 100, None, dict(silent=True), "house mix"),
        (ep.shots, 100, None, dict(graphics=False), "Expected captioned"),
        (ep.shots, 100, None, dict(external_mix=ep.path("audio/master.wav")), "house mix"),
    ]:
        movie = cut(ep, shots, scale, samples, **options)
        assert movie != master
        with pytest.raises(ValueError, match=reason):
            verify(ep, movie, release="captioned")
    assert digest(checks) == before
    report = verify(ep, movie)
    assert report["scope"] == "technical" and not report["delivery_verified"]
    assert cut(ep, ep.shots, 100, None) == master
    assert not checks.exists()


def test_bad_or_missing_receipt(ep):
    movie = cut(ep, ep.shots, 100, None)
    receipt = movie.with_suffix(".cut.json")
    data = read(receipt)
    data["png_sha256"].reverse()
    write(receipt, data)
    with pytest.raises(ValueError, match="checksum"):
        verify(ep, movie, release="captioned")
    write(receipt, None)
    with pytest.raises(ValueError, match="Malformed"):
        verify(ep, movie, release="captioned")
    receipt.unlink()
    with pytest.raises(ValueError, match="Missing cut receipt"):
        verify(ep, movie, release="captioned")
    assert not verify(ep, movie)["delivery_verified"]


def test_cli(ep):
    assert parser().parse_args(["cut", "--graphics-only"]).graphics_only
    args = parser().parse_args(["verify", "file.mp4", "--release", "graphics-only", "--check-frames"])
    assert args.release == "graphics-only" and args.check_frames
    names = {
        default_movie(ep, ep.shots, "captioned", scale, samples, native, crf, dict(kind="house"))
        for scale, samples, native, crf in [
            (100, None, False, 16),
            (100, None, False, 19),
            (100, 3, False, 16),
            (200, None, True, 16),
            (200, None, False, 16),
        ]
    }
    assert len(names) == 5 and ep.path("fixture.mp4") in names


def test_interrupted_assembly_keeps_previous_delivery(ep, monkeypatch):
    from studio import finish

    movie = cut(ep, ep.shots, 100, None)
    verify(ep, movie, release="captioned")
    protected = [movie, movie.with_suffix(".cut.json"), movie.with_suffix(".checks.json")]
    before = [digest(p) for p in protected]

    def revise_edit(episode, n, frame):
        if n == 2:
            write(episode.home / "edit/captions.json", [[0, 24, "Tiny."]])

    monkeypatch.setattr(finish, "labels", revise_edit)
    with pytest.raises(ValueError, match="changed during assembly"):
        cut(ep, ep.shots, 100, None)
    assert [digest(p) for p in protected] == before
    assert not list(movie.parent.glob("*.part.mp4"))
    with pytest.raises(ValueError, match="captions_sha256"):
        verify(ep, movie, release="captioned")
    assert not protected[-1].exists()


def test_master_and_recipe_errors_are_actionable(ep):
    movie = cut(ep, ep.shots, 100, None)
    stage = renderer.folder(ep, ep.shots[0], 100)
    write(stage / "recipe.json", {"samples": 1})
    with pytest.raises(ValueError, match="Render recipe mismatch"):
        cut(ep, ep.shots, 100, None)
    write(ep.path("audio/master.json"), None)
    with pytest.raises(ValueError, match="Malformed master receipt"):
        verify(ep, movie, release="captioned")


def test_supersampling_and_custom_report(ep):
    plates(ep, 200, 4)
    movie = cut(ep, ep.shots, 200, 4, native=True)
    report = ep.path("qc.json")
    result = verify(ep, movie, report, release="captioned", uhd=True)
    assert read(report) == result and result["percentage"] == 200
    with pytest.raises(ValueError, match="dimensions"):
        verify(ep, movie, report, release="captioned")
    assert not report.exists()
    for protected in (movie, movie.with_suffix(".cut.json")):
        before = digest(protected)
        with pytest.raises(ValueError, match="separate"):
            verify(ep, movie, protected)
        assert digest(protected) == before


def test_doctor_checks_one_shared_ocean_source(monkeypatch, capsys):
    from studio import __main__, backends

    calls = []

    def check(episode, shot):
        if "scenes/swell" in shot.inputs:
            calls.append(episode.name)
            return "swell"
        return None

    monkeypatch.setattr(__main__, "executable", lambda name: name)
    monkeypatch.setattr(backends, "preflight_swell", check)
    monkeypatch.setattr(renderer, "recipe", lambda *args: {})
    __main__.run(parser().parse_args(["doctor"]))
    assert calls == ["habakkuk"]
    assert capsys.readouterr().out.count("Ocean backend swell") == 1


def test_non_millisecond_cut_keeps_its_last_aac_block(ep):
    # 85 frames at 24 fps ends 16 samples into the last AAC frame. A movie
    # timeline rounded down to milliseconds can discard this frame entirely.
    card = ep.home / "episode.json"
    data = read(card)
    data["frames"] = data["shots"][1]["end"] = 85
    write(card, data)
    longer = Episode(ep.name)
    wave = 0.17 * np.sin(2 * np.pi * 440 * np.arange(longer.mix_samples) / longer.sr)
    path = longer.path("audio/master.wav")
    sf.write(path, np.stack([wave, wave], axis=1), longer.sr)
    write(
        path.with_suffix(".json"), dict(inputs=mix_inputs(longer), hashes={"master.wav": digest(path)})
    )
    plates(longer)
    video = cut(longer, longer.shots, 100, None)
    report = verify(longer, video, release="captioned", check_frames=True)
    assert report["delivery_verified"]
    ts, nb = (
        subprocess.check_output(
            [
                project.executable("ffprobe"),
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=time_base,duration_ts",
                "-of",
                "csv=p=0",
                str(video),
            ],
            text=True,
        )
        .strip()
        .split(",")
    )
    assert Fraction(ts) * int(nb) == Fraction(85, 24)
