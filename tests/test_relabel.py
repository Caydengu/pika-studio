"""A better disclosure must leave the timing, sound and photographed evidence alone."""

from copy import deepcopy
from shutil import copytree
import pytest

from studio import finish, project, relabel, renderer, sound
from studio.project import Episode, fingerprint, read, write
from studio.verify import verify
from test_compare_edits import active_edit as active_edit, releases as releases, mutate


@pytest.mark.parametrize("change", ["time", "script", "another", "no_change"])
def test_relabel_changes_the_matching_cues_only(change):
    old = dict(
        context_rules={"proposal": "Plan", "archive": "Photo"},
        events={"fly": 24},
        editorial_labels=[
            {"text": "Photo", "first": 0, "stop": "fly"},
            {"text": "Plan", "first": "fly", "stop": 72},
        ],
    )
    new = deepcopy(old)
    new["context_rules"]["proposal"] = new["editorial_labels"][1]["text"] = "Plan in 3D"
    assert relabel._only_label(old, new, "proposal") == (("Plan", "Plan in 3D"), [[24, 72]])
    if change == "time":
        new["editorial_labels"][1]["stop"] = 70
    elif change == "script":
        new["title"] = "Surprise"
    elif change == "another":
        new["editorial_labels"][0]["text"] = "Snapshot"
    else:
        new = old
    with pytest.raises(ValueError):
        relabel._only_label(old, new, "proposal")


@pytest.mark.parametrize("mode", ["clean", "captioned"])
def test_change_status_in_full_edition_and_trim(active_edit, tmp_path, monkeypatch, mode):
    base = tmp_path / "project"
    prior = tmp_path / "previous"
    copytree(project.ROOT / "episodes", base / "episodes")
    monkeypatch.setattr(project, "ROOT", base)
    monkeypatch.setattr(renderer, "ROOT", base)
    home = base / "episodes" / "demo"
    monkeypatch.setattr(renderer, "DRIVER", home / "scenes" / "plate.py")
    old, new = home / "episode.json", home / "edits/short/episode.json"
    cuts = []
    ep = Episode("demo@short")
    copytree(active_edit.parent.build_root / "frames", ep.parent.build_root / "frames")
    sound.mix(ep)
    for name, label in (("before", "Image"), ("after", "3D image")):
        for file in (old, new):
            doc = read(file)
            doc["context_rules"] = {"illustration": label}
            doc["editorial_labels"] = [{"first": 0, "stop": 26, "text": label}]
            write(file, doc)
        if name == "before":
            copytree(base / "episodes", prior)
        ep = Episode("demo@short")
        path = ep.path(name + ".mp4")
        finish.cut(ep, ep.shots, 100, None, output=path, clean=mode == "clean")
        verify(ep, path, release=mode, check_frames=True)
        cuts.append(path)
    p0, p1 = cuts
    result = tmp_path / "audit.json"
    now = base / "episodes"
    relabel.main(
        [
            str(p0),
            str(p1),
            "--prior",
            str(prior),
            "--current",
            str(now),
            "--kind",
            "illustration",
            "--pictures",
            "--out",
            str(result),
        ]
    )
    d = read(result)
    assert str(tmp_path) not in result.read_text()
    assert d["windows"] == [[0, 26]] and d["frames"] == 36
    if mode == "clean":
        assert "phone" not in d
        assert d["movies"][0] == d["movies"][1]
    else:
        assert d["phone"]["label_frames"] == 26
        assert (
            d["phone"]["minimum_during"]["mean_abs_delta"]
            > d["phone"]["maximum_outside"]["mean_abs_delta"]
        )
    assert d["labels"] == ["Image", "3D image"]
    assert d["timeline_samples_per_channel"] == 72000
    args = (p0, p1, prior, now, "illustration")
    with pytest.raises(ValueError, match="episode file"):
        relabel.check(p0, p1, now, now, "illustration")
    with monkeypatch.context() as patch:
        patch.setattr(relabel, "_audio", lambda path: dict(samples_per_channel=72000, sha256=path.name))
        with pytest.raises(ValueError, match="stereo"):
            relabel.check(*args)
    original = read(p1.with_suffix(".cut.json"))["source_frames"][5]
    mutate(p1, lambda cut: cut["source_frames"][5].__setitem__(1, fingerprint("another drawing")))
    with pytest.raises(ValueError, match="Source frame"):
        relabel.check(*args)
    mutate(p1, lambda cut: cut["source_frames"].__setitem__(5, original))
    mutate(p1, lambda cut: cut.update(projections_sha256=fingerprint("other")))
    with pytest.raises(ValueError, match="measurement"):
        relabel.check(*args)
    mutate(p1, lambda cut: cut["inputs"].update(captions_sha256=fingerprint("spelling")))
    with pytest.raises(ValueError, match="captions"):
        relabel.check(*args)
