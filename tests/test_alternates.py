"""Short conform using only the retained PNGs. No Blender, source master or prior mix required."""

from dataclasses import asdict
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image
import pytest
import soundfile as sf

from studio import evidence, events, finish, look, project, renderer, sound, sync_report, titles
from studio.project import Episode, Shot, digest, read, write
from studio.provenance import check_release
from studio.scriptcheck import record_transcript
from studio.verify import verify


@pytest.fixture
def edit(tmp_path, monkeypatch):
    monkeypatch.setattr(project, "ROOT", tmp_path)
    monkeypatch.setattr(renderer, "ROOT", tmp_path)
    monkeypatch.setattr(renderer, "DRIVER", tmp_path / "studio/blender.py")
    base = tmp_path / "episodes/demo"
    (base / "scenes").mkdir(parents=True)
    (base / "scenes/test.py").write_text("# shared scene")
    shots = [
        Shot("a", "test", 0, 30, "First", "proposal", [], sync=["hit", "after"]),
        Shot("omit", "test", 30, 60, "Unused", "illustration", []),
        Shot("b", "test", 60, 90, "Last", "proposal", [], locators={"x": [0, 0, 0], "y": [1, 0, 0]}),
    ]
    write(
        base / "episode.json",
        dict(
            title="Original",
            size=[270, 480],
            fps=24,
            frames=90,
            audio_rate=48000,
            events={"hit": 1, "after": 26},
            shots=[asdict(s) for s in shots],
            look={"base": {"grain": 1.0}, "shots": {"a": {"balance": 0.5}, "omit": {"lift": 1.0}}},
            narration=[dict(id="main", text="Original", claims=["source"])],
        ),
    )
    write(
        base / "source/claims.json",
        dict(
            references=dict(ref=dict(url="https://example.org", locator="p.1")),
            claims=dict(source=dict(basis="fixture", sources=["ref"])),
            pictures={k: dict(claims=["source"], interpretation="test") for k in ("a", "omit", "b")},
        ),
    )
    home = base / "edits/short"
    write(
        home / "episode.json",
        dict(
            title="Short",
            shots=[{"id": "b", "in": 4, "out": 28}, {"id": "a", "in": 2, "out": 26}],
            narration=[dict(id="alt", text="Sea Ice", claims=["source"])],
            events=dict(hit=24),
            mix={"foley": [-24, 4]},
            parent_stems=["foley"],
            measurements=[dict(shot="b", a="x", b="y", metres=1, start=0, full=4, end=21)],
            editorial_labels=[dict(first=0, stop=24, text="Model")],
            label_clearance={"b": {"y": 0.02}},
            caption_guards={"Ice": "a"},
            transcript={"required": True},
        ),
    )
    write(home / "edit/captions.json", [[0, 24, "Sea"], [24, 48, "Ice"]])
    return Episode("demo@short", build_root=tmp_path / "renders")


def test_cut_clock_and_evidence(edit):
    assert edit.home == edit.parent.home / "edits/short"
    assert edit.data == read(edit.home / "episode.json")
    assert [(s.id, s.start, s.end) for s in edit.shots] == [("b", 0, 24), ("a", 24, 48)]
    assert events.marks(edit)["hit"] == dict(frame=24, local=3, time=1.0, shot="a", sample=48000)
    assert look.for_timeline(edit)["a"] == look.for_timeline(edit.parent)["a"]
    assert set(evidence.build(edit)["shots"]) == {"a", "b"}
    assert evidence.build(edit)["shots"]["a"]["picture"] == edit.sources["pictures"]["a"]
    assert "00:00:02,000" in titles.export(edit).read_text()
    write(edit.home / "edit/captions.json", [[0, 23, "Sea"], [23, 48, "Ice"]])
    with pytest.raises(ValueError, match="overlaps b"):
        titles.load(edit)


@pytest.mark.parametrize(
    "change",
    [
        {"shots": []},
        {"shots": [{"id": "a", "in": 0, "out": 1}] * 2},
        {"shots": [{"id": "missing", "in": 0, "out": 30}]},
        *[
            {"shots": [{"id": "a", "in": a, "out": b}]}
            for a, b in [(-1, 26), (0, 31), (3, 3), (4, 3), (True, 28), (0, 29.0)]
        ],
        {"fps": 24},
        {"size": [270, 480]},
        {"audio_rate": 48000},
        {"frames": 48},
        {"look": {}},
        {"parent_stems": ["typo"]},
        {"events": {"hit": 48}},
    ],
)
def test_reject_invalid_edits(edit, change):
    write(edit.home / "episode.json", edit.data | change)
    with pytest.raises(ValueError):
        Episode(edit.name)


def test_protect_original(edit):
    with pytest.raises(ValueError, match="variant"):
        Episode(edit.name, "wide")
    for name in ("demo@", "demo@../a", "demo@short@other"):
        with pytest.raises(ValueError):
            Episode(name)
    src = edit.parent
    movie = src.path("demo.mp4")
    checks = movie.with_suffix(".checks.json")
    write(checks, {"original": True})
    edit.build_root.mkdir(parents=True)
    edit.path("alias").symlink_to(src.build_root, target_is_directory=True)
    edit.path("linked").hardlink_to(checks)
    for path in (movie, edit.build_root / "alias/demo.mp4", edit.build_root / "linked"):
        with pytest.raises(ValueError, match="alternate outputs"):
            finish.cut(edit, edit.shots, 100, None, path)
        with pytest.raises(ValueError, match="alternate outputs"):
            finish.sheet(edit, edit.shots, 100, None, path)
    with pytest.raises(ValueError, match="alternate outputs"):
        verify(edit, movie)
    with pytest.raises(ValueError, match="alternate outputs"):
        verify(edit, edit.path("demo.mp4"), out=checks)
    with pytest.raises(ValueError, match="alternate outputs"):
        sync_report.generate(edit, src.path("sync.html"))
    assert read(checks) == {"original": True}
    with pytest.raises(ValueError, match="source episode"):
        renderer.render(edit, edit.shots[0])


def _audio(edit):
    voice = edit.home / "voice"
    write(voice / "take.json", dict(language="English", text="Sea Ice", sample_rate=48000, seconds=2))
    write(
        voice / "timings.json",
        [dict(start=0.1, end=0.8, word="Sea"), dict(start=1, end=1.8, word="Ice")],
    )
    write(voice / "edits.json", [[0, 2, 0]])
    sf.write(voice / "take.flac", np.sin(np.arange(96000) * 0.06) * 0.1, 48000)
    record_transcript(edit)
    stem = edit.parent.home / "edit/foley.py"
    stem.parent.mkdir()
    stem.write_text(
        "import numpy as np\ndef render(sr,n,at):\n"
        "    assert n==96000 and at['hit']==1.0\n"
        "    return 0.1*np.sin(np.arange(n)[:,None]*0.08)*np.ones((1,2))\n"
    )
    bank = edit.parent.home / "assets/sound/bank.json"
    write(bank, {"v": 1})
    return stem, bank


def test_parent_stem_is_opt_in_and_pinned(edit):
    stem, bank = _audio(edit)
    master = sound.mix(edit)
    sources = read(master.with_suffix(".json"))["inputs"]["source"]
    assert sources["edit/foley.py"] == digest(stem)
    assert sources["assets/sound/bank.json"] == digest(bank)
    assert "edits/short/voice/take.flac" in sources
    for path in (stem, bank, edit.home / "voice/edits.json"):
        old = path.read_bytes()
        path.write_bytes(old + b" ")
        with pytest.raises(ValueError, match="mix again"):
            sound.checked_master(edit)
        path.write_bytes(old)
    edit.data["events"].clear()
    with pytest.raises(ValueError, match="hit.*foley"):
        sound.music(stem, edit)
    edit.data.pop("parent_stems")
    with pytest.raises(FileNotFoundError):
        sound.mix_inputs(edit)
    shutil.copy(stem, edit.home / "edit/foley.py")
    local = sound.mix_inputs(edit)["source"]
    assert "edits/short/edit/foley.py" in local and "assets/sound/bank.json" not in local


def _plates(edit):
    from studio.frame_manifest import record

    paths = []
    for shot, first in zip(edit.shots, [5, 3], strict=True):
        parent = edit.parent
        original = parent.select(shot.id)[0]
        folder = renderer.folder(parent, original, 100)
        assert renderer.folder(edit, shot, 100) == folder
        write(folder / "recipe.json", renderer.recipe(parent, original, 100))
        for n in range(first, first + 24):
            path = folder / f"{n:04d}.png"
            Image.new("RGB", edit.size(100), (45 + n + original.start, 65, 84)).save(path)
            if shot.locators:
                write(
                    path.with_suffix(".projection.json"),
                    dict(
                        frame=n,
                        shot="b",
                        sha256=digest(path),
                        points={"x": [0.16, 0.22, 10], "y": [0.64, 0.25, 11]},
                    ),
                )
            paths.append(path)
        record(folder, original, renderer.recipe(parent, original, 100), range(first, first + 24))
    return paths


@pytest.mark.skipif(
    not all(shutil.which(os.getenv(k.upper(), k)) for k in ("ffmpeg", "ffprobe")),
    reason="Requires FFmpeg and FFprobe",
)
def test_real_short_release_and_fresh_cli(edit, tmp_path, monkeypatch):
    root = project.__file__
    for sub in ("studio", "assets/fonts", "assets/styles"):
        shutil.copytree(
            Path(root).parents[1] / sub, tmp_path / sub, ignore=shutil.ignore_patterns("__pycache__")
        )
    _audio(edit)
    paths = _plates(edit)
    original = edit.parent
    for name in (
        "demo.mp4",
        "demo.cut.json",
        "demo.checks.json",
        "audio/master.wav",
        "audio/master.json",
    ):
        write(original.path(name), {"sentinel": name})
    protected = {p: digest(p) for p in original.build_root.rglob("*") if p.is_file()}
    assert renderer.sequence(edit) == paths
    # Both sync events lie just outside the retained [2, 26) source frames.
    # They remain in the parent recipe even though the short has its own hit cue.
    spec = renderer.recipe(edit, edit.shots[1], 100)
    assert spec["beats"] == {"hit": 2, "after": 27}
    assert spec["shot"]["start"] == 0 and spec["shot"]["end"] == 30
    assert edit.data["events"] == {"hit": 24}
    assert finish.sheet(edit, edit.shots, 100, None).is_file()
    sound.mix(edit)
    frames = []
    process = look.process

    def capture(image, n, settings):
        frames.append(n)
        return process(image, n, settings)

    monkeypatch.setattr(look, "process", capture)
    movie = finish.cut(edit, edit.shots, 100, None)
    assert movie == edit.path("demo@short.mp4")
    assert frames == [*range(64, 88), *range(2, 26)]
    receipt = read(movie.with_suffix(".cut.json"))
    assert receipt["png_sha256"] == [digest(p) for p in paths]
    assert receipt["inputs"]["source_episode"] == "demo"
    assert [(s["source_in"], s["source_out"]) for s in receipt["inputs"]["shots"]] == [(4, 28), (2, 26)]
    plain = finish.cut(edit, edit.shots, 100, None, graphics_only=True)

    def cli(module, *args):
        cmd = [
            sys.executable,
            "-m",
            module,
            "--episode",
            edit.name,
            "--build-root",
            tmp_path / "renders",
            *args,
        ]
        subprocess.run(cmd, cwd=tmp_path, check=True, timeout=30)

    cli("studio", "verify", movie, "--release", "captioned", "--check-frames")
    result = read(movie.with_suffix(".checks.json"))
    assert result["delivery_verified"] and result["frames_rechecked"]
    assert result["decoded_frames"] == 48 and result["samples_per_channel"] == 96000
    cli("studio.sync_report", "--movie", movie)
    assert "Local frame 3" in edit.path("sync.html").read_text()
    cli("studio.caption_parity", movie, plain, "--out", edit.path("parity.json"))
    assert read(edit.path("parity.json"))["status"] == "pass"
    assert all(digest(path) == value for path, value in protected.items())
    # The source coordinates must stay tied to their original local frame numbers.
    sidecar = paths[3].with_suffix(".projection.json")
    data = read(sidecar)
    write(sidecar, data | {"frame": 4})
    with pytest.raises(ValueError, match="Missing or damaged b frame 8"):
        renderer.sequence(edit)
    data["points"]["x"][0] += 0.01
    write(sidecar, data)
    with pytest.raises(ValueError, match="Projected graphics"):
        check_release(edit, movie, "captioned", edit.size(100), True)
    shutil.rmtree(original.path("frames"))
    assert check_release(edit, movie, "captioned", edit.size(100)) == digest(movie)
    with pytest.raises(ValueError, match="Missing or damaged"):
        check_release(edit, movie, "captioned", edit.size(100), True)


def test_cli_rejects_artist_commands_and_parent_output_aliases(edit, tmp_path):
    shutil.copytree(
        Path(project.__file__).parent, tmp_path / "studio", ignore=shutil.ignore_patterns("__pycache__")
    )
    shutil.copytree(Path(project.__file__).parents[1] / "assets/styles", tmp_path / "assets/styles")
    home = tmp_path / "build/demo"
    sentinel = home / "demo.mp4"
    write(sentinel, {"protected": True})
    builds = home / "edits/short"
    builds.mkdir(parents=True)
    (builds / "parent").symlink_to(home, target_is_directory=True)
    alias = builds / "parent/demo.mp4"

    def reject(module, *args, reason="source episode"):
        cmd = [sys.executable, "-m", module, "--episode", edit.name, *args]
        result = subprocess.run(cmd, cwd=tmp_path, text=True, capture_output=True, timeout=20)
        assert result.returncode and reason in result.stderr and "Traceback" not in result.stderr
        assert read(sentinel) == {"protected": True}
        return result.stderr

    assert "python -m studio.takes --episode demo@short --render" in reject(
        "studio", "render", "--blend"
    )
    assert "python -m studio --episode demo doctor" in reject("studio", "doctor")
    reject("studio.package_motion", "--shot", "b")
    reject("studio.archive", "--native", "--out", builds / "artist.zip")
    reject("studio.mask_check")
    for module, args in [
        ("studio", ["cut", "--out", alias]),
        ("studio", ["sheet", "--output", alias]),
        ("studio", ["verify", sentinel]),
        ("studio.sync_report", ["--output", alias]),
        ("studio.caption_parity", ["first.mp4", "second.mp4", "--out", alias]),
    ]:
        reject(module, *args, reason="alternate outputs")
