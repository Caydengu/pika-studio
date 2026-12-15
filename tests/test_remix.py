"""The looping alternative has its own copy of the edit and smooth silent boundaries."""

from pathlib import Path
import shutil

import numpy as np
import pytest

from episodes.habakkuk.edit import tide
from studio import project, remix, sound, scriptcheck
from studio.project import Episode, read, write


@pytest.fixture
def source(tmp_path, monkeypatch):
    src = project.ROOT / "episodes/habakkuk"
    new = tmp_path / "episodes/habakkuk"
    edit = Path("edits/short")
    shutil.copytree(src / edit, new / edit)
    for name in ["episode.json", "source/claims.json", "edit/tide.py", "edit/foley.py"]:
        (new / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / name, new / name)
    monkeypatch.setattr(project, "ROOT", tmp_path)
    return Episode("habakkuk@short")


def copy(source):
    return remix.create(source, "sea", "tide", -34.25, 2.2)


def test_same_edit_and_transcript_but_independent_inputs(source):
    before = remix._snapshot(source.home)
    dest = Episode(copy(source))
    assert dest.name == "habakkuk@sea" and dest.total == source.total and dest.shots == source.shots
    assert "tide" not in source.data["mix"]
    assert dest.data["mix"] == source.data["mix"] | {"tide": [-34.25, 2.2]}
    assert sound._stem(dest, "tide") == dest.parent.home / "edit/tide.py"
    scriptcheck.check_transcript(dest)
    assert remix._snapshot(source.home) == before
    for path, sha in before.items():
        if path == Path("episode.json"):
            continue
        assert project.digest(dest.home / path) == sha and not (dest.home / path).samefile(
            source.home / path
        )
    with pytest.raises(ValueError, match="new edit"):
        copy(source)


@pytest.mark.parametrize(
    "name,stem,level,duck",
    [
        ("../test", "tide", -34.25, 2.2),
        ("trial", "../tide", -34.25, 2.2),
        ("trial", "dialogue", -20, 0),
        ("trial", "tide", float("nan"), 0),
        ("trial", "tide", -30, -1),
        ("trial", "foley", -21, 3),
        ("trial", "missing", -20, 2),
    ],
)
def test_reject_invalid_layer_settings(source, name, stem, level, duck):
    with pytest.raises(ValueError):
        remix.create(source, name, stem, level, duck)
    assert not (source.home.parent / "trial").exists()


def test_reject_changed_or_linked_files(source, monkeypatch):
    original = source.home / "voice/take.flac"
    linked = original.with_name("linked")
    linked.symlink_to(original)
    with pytest.raises(ValueError, match="linked source"):
        copy(source)
    linked.unlink()
    original_copy = shutil.copyfile

    def replace(*args, **kwargs):
        target = original_copy(*args, **kwargs)
        if args[0] == original:
            original.write_bytes(b"new")
        return target

    monkeypatch.setattr(remix.shutil, "copyfile", replace)
    with pytest.raises(ValueError, match="changed"):
        copy(source)
    assert not (source.home.parent / "sea").exists()


def test_no_stale_clock(source):
    path = source.home / "episode.json"
    write(path, read(path) | dict(title="A different reading"))
    with pytest.raises(ValueError, match="Reload"):
        copy(source)


def test_surface_return_is_local_and_has_no_exposed_click():
    sr = 48000
    events = {"deck": 1.0, "dive": 2.0}
    wave = tide.render(sr, sr * 3, events)
    assert wave.shape == (sr * 3, 2) and np.isfinite(wave).all()
    assert not wave[round(0.48 * sr) : -round(0.69 * sr)].any()
    assert not wave[[0, -1]].any() and np.max(np.abs(wave[[1, -2]])) < 1e-4
    assert np.std(wave[: sr // 4].mean(axis=1)) > 0.001 and np.std(wave[-sr // 4 :].mean(axis=1)) > 0.001
    assert np.array_equal(wave, tide.render(sr, sr * 3, events))
    with pytest.raises(ValueError, match="space"):
        tide.render(sr, sr * 3, dict(events, dive=2.2))
