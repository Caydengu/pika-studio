"""Exercise the parent/edit boundary with a disposable copy of the editorial files."""

import json
from uuid import UUID

import numpy as np
import pytest
import soundfile as sf

from studio import edit_events, project, scriptcheck, sound
from studio.project import Episode, atomic_output, digest, write


@pytest.fixture
def edit(tmp_path, monkeypatch):
    base = Episode("habakkuk")
    monkeypatch.setattr(project, "ROOT", tmp_path)
    parent = tmp_path / "episodes/habakkuk"
    write(parent / "episode.json", base.data)
    write(parent / "source/claims.json", base.sources)
    short = parent / "edits/short"
    write(
        short / "episode.json",
        dict(
            title="Short",
            shots=[{"id": "ice", "in": 2, "out": 50}],
            events={"ice_break": 35},
            narration=[dict(id="line", text="Ice", claims=["material"])],
            transcript={"required": True},
            mix={},
        ),
    )
    return Episode("habakkuk@short")


def test_atomic_output_exclusive_and_clean(tmp_path, monkeypatch):
    original = tmp_path / "old"
    original.write_bytes(b"keep")
    target = tmp_path / "target.json"
    with pytest.raises(RuntimeError):
        with atomic_output(target) as stream:
            stream.write(b"incomplete")
            raise RuntimeError("interrupted")
    assert list(tmp_path.iterdir()) == [original]
    key = UUID(int=12)
    monkeypatch.setattr(project, "uuid4", lambda: key)
    link = tmp_path / f".{key.hex}.tmp"
    link.symlink_to(original)
    with pytest.raises(FileExistsError):
        write(target, {"bad": True})
    assert link.is_symlink() and original.read_bytes() == b"keep" and not target.exists()


def test_mix_cannot_write_through_old_scratch_names(edit):
    voice = edit.home / "voice"
    write(voice / "take.json", dict(language="English", text="Ice", sample_rate=48000, seconds=2))
    write(voice / "timings.json", [dict(word="Ice", start=0.2, end=1.2)])
    write(voice / "edits.json", [[0, 2, 0]])
    sf.write(voice / "take.flac", 0.08 * np.sin(np.arange(96000) * 0.06), 48000)
    scriptcheck.record_transcript(edit)
    protected = edit.parent.path("audio/master.wav")
    protected.parent.mkdir(parents=True)
    protected.write_bytes(b"keep")
    before = digest(protected)
    folder = edit.path("audio")
    folder.mkdir(parents=True)
    traps = [
        folder / name
        for name in (
            "master.part.wav",
            "dialogue.part.wav",
            "master.json.tmp",
            "voice.words.json.tmp",
            "mix.json.tmp",
        )
    ]
    for trap in traps:
        trap.symlink_to(protected)
    result = sound.mix(edit)
    assert sf.info(result).frames == edit.mix_samples
    assert sound.checked_master(edit) == result
    assert all(trap.is_symlink() for trap in traps) and digest(protected) == before
    (folder / "voice.flac").unlink()
    (folder / "voice.flac").symlink_to(protected)
    with pytest.raises(ValueError, match="alternate outputs"):
        sound.mix(edit)
    assert digest(protected) == before


def test_build_root_outside_sources(edit, tmp_path):
    alias = tmp_path / "shortcut"
    alias.symlink_to(edit.parent.home, target_is_directory=True)
    for root in (edit.home, edit.parent.home.parent, alias):
        with pytest.raises(ValueError, match="alternate outputs"):
            Episode(edit.name, build_root=root)


@pytest.mark.parametrize("alias", ["file", "directory", "hardlink", "bank"])
def test_no_untracked_parent_stem_or_bank(edit, alias):
    edit.data["mix"] = {"score": [-22, 6]}
    parent = edit.parent.home / "edit/score.py"
    parent.parent.mkdir()
    parent.write_text("# parent")
    local = edit.home / "edit/score.py"
    if alias == "directory":
        local.parent.symlink_to(parent.parent, target_is_directory=True)
    else:
        local.parent.mkdir()
        if alias == "hardlink":
            local.hardlink_to(parent)
        elif alias == "file":
            local.symlink_to(parent)
        else:
            local.write_text("# local")
            bank = edit.home / "assets/sound"
            bank.parent.mkdir()
            bank.symlink_to(edit.parent.home / "assets/sound", target_is_directory=True)
    with pytest.raises(ValueError, match="unlinked"):
        sound.mix_inputs(edit)


@pytest.mark.parametrize("value", [None, {}, {"required": False}, {"required": 1}])
def test_transcript_cannot_be_downgraded(edit, value):
    if value is None:
        edit.data.pop("transcript")
    else:
        edit.data["transcript"] = value
    write(edit.home / "episode.json", edit.data)
    with pytest.raises(ValueError, match="transcript.required"):
        Episode(edit.name)
    with pytest.raises(ValueError, match="transcript.required"):
        scriptcheck.check_transcript(edit)


def test_disclosure_at_new_first_frame_and_source_clearance(edit):
    path = edit.home / "episode.json"
    data = edit.data | {"shots": [{"id": "long", "in": 2, "out": 50}]}
    write(path, data)
    with pytest.raises(ValueError, match="context rule"):
        Episode(edit.name)
    title = edit.parent.data["context_rules"]["proposal"]
    data["context_rules"] = {"proposal": title}
    write(path, data)
    with pytest.raises(ValueError, match="Open long"):
        Episode(edit.name)
    data["editorial_labels"] = [dict(first=0, stop=24, text=title)]
    write(path, data)
    with pytest.raises(ValueError, match="clearance"):
        Episode(edit.name)
    data["label_clearance"] = edit.parent.data["label_clearance"]
    write(path, data)
    assert Episode(edit.name).total == 48


@pytest.mark.parametrize("name", ["lake", "pipes"])
def test_context_governed_by_source_kind(edit, name):
    path = edit.home / "episode.json"
    source = edit.parent.select(name)[0]
    kind = source.kind
    rules = edit.parent.data["context_rules"]
    if kind not in rules:
        # Custom disclosures that have no kind-wide rule remain editorial.
        data = edit.data | {
            "shots": [{"id": name, "in": 0, "out": 48}],
            "editorial_labels": [dict(first=0, stop=48, text="Illustrative cutaway")],
        }
        write(path, data)
        assert project.label_schedule(Episode(edit.name)) == [(0, 48, "Illustrative cutaway")]
        return
    data = edit.data | {
        "shots": [{"id": name, "in": 0, "out": 48}],
        "context_rules": {kind: "Misleading label"},
        "editorial_labels": [dict(first=0, stop=48, text="Misleading label")],
    }
    write(path, data)
    with pytest.raises(ValueError, match="context rule"):
        Episode(edit.name)
    data["context_rules"][kind] = rules[kind]
    data["editorial_labels"][0]["text"] = rules[kind]
    write(path, data)
    assert Episode(edit.name).total == 48


def test_projected_events_are_read_only_and_half_open(edit, capsys):
    base = edit.parent
    start = base.select("ice")[0].start
    base.data["events"].update(
        before=start + 1,
        first=start + 2,
        inside=start + 3,
        omitted=start + 4,
        last=start + 49,
        after=start + 50,
    )
    write(base.home / "episode.json", base.data)
    edit.data["shots"].insert(0, {"id": "pulp", "in": 1, "out": 25})
    edit.data["events"] = dict(first=24, inside=26, last=71, after=23, new=17)
    write(edit.home / "episode.json", edit.data)
    before = digest(edit.home / "episode.json")
    rows = edit_events.project_events(Episode(edit.name))
    assert rows["before"]["reason"] == rows["after"]["reason"] == "trimmed"
    assert rows["after"]["authored_frame"] == 23 and rows["after"]["projected_frame"] is None
    assert rows["first"]["status"] == rows["last"]["status"] == "same"
    assert rows["inside"] == dict(
        shot="ice",
        source_frame=start + 3,
        projected_frame=25,
        authored_frame=26,
        delta=1,
        status="shifted",
        reason=None,
    )
    assert rows["omitted"]["projected_frame"] == 26 and rows["omitted"]["reason"] == "cue_omitted"
    assert rows["deck"]["reason"] == "shot_omitted"
    edit_events.main(["--episode", edit.name])
    report = json.loads(capsys.readouterr().out)
    assert report["events"] == rows and report["new_events"] == {"new": 17}
    assert digest(edit.home / "episode.json") == before and not edit.build_root.exists()
    with pytest.raises(ValueError, match="alternate"):
        edit_events.project_events(base)
