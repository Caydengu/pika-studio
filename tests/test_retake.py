"""One reshot background in a trimmed, reordered picture edit."""

from shutil import copytree

from PIL import Image
import pytest

from studio import finish, frame_manifest, project, renderer, retake
from studio.project import Episode, fingerprint, read, write
from studio.verify import verify
from test_compare_edits import active_edit as active_edit, releases as releases, mutate


def test_same_cut_new_camera(active_edit, tmp_path, monkeypatch):
    root = tmp_path / "example"
    copytree(project.ROOT / "episodes", root / "episodes")
    monkeypatch.setattr(project, "ROOT", root)
    monkeypatch.setattr(renderer, "ROOT", root)
    home = root / "episodes" / "demo"
    monkeypatch.setattr(renderer, "DRIVER", home / "scenes" / "plate.py")
    config = home / "episode.json"
    data = read(config)
    data["shots"][1]["module"] = "cloud"
    write(config, data)
    from studio import sound

    ep = Episode("demo@short")
    sound.mix(ep)
    before, after = ep.path("one.mp4"), ep.path("two.mp4")
    for version, path in enumerate((before, after)):
        (home / "scenes" / "cloud.py").write_text(f"# sky number {version}")
        for shot in ep.parent.shots:
            if version and shot.id == "sea":
                continue
            folder = renderer.folder(ep.parent, shot, 100)
            write(folder / "recipe.json", renderer.recipe(ep.parent, shot, 100))
            for f in shot.frames("all"):
                im = Image.new(
                    "RGB", ep.parent.size(100), (41 + f * 3, 75 + shot.start, 120 + version * 53)
                )
                im.save(folder / f"{f:04d}.png")
            frame_manifest.approve_existing(ep.parent, shot, 100)
        finish.cut(ep, ep.shots, 100, None, output=path)
        verify(ep, path, release="captioned", check_frames=True)
    out = tmp_path / "retake.json"
    retake.main([str(before), str(after), "--shot", "sky", "--out", str(out)])
    record = read(out)
    assert record["changed_source_frames"] == list(range(18))
    assert record["unchanged_source_count"] == 18
    assert record["timeline_samples_per_channel"] == 72000
    assert str(root) not in out.read_text()
    with pytest.raises(ValueError, match="second camera"):
        retake.check(before, after, "sea")
    with pytest.raises(ValueError, match="named shot"):
        retake.check(before, after, "ice")
    with pytest.raises(ValueError, match="two renders"):
        retake.check(before, before, "sky")
    with monkeypatch.context() as patch:
        patch.setattr(retake, "_audio", lambda file: dict(samples_per_channel=72000, sha256=file.name))
        with pytest.raises(ValueError, match="soundtracks"):
            retake.check(before, after, "sky")

    def add_stale_frame(cut):
        cut["source_frames"][18][0] = cut["png_sha256"][18] = fingerprint("wrong")

    mutate(after, add_stale_frame)
    with pytest.raises(ValueError, match="Unexpected replacement at frame 18"):
        retake.check(before, after, "sky")
    mutate(after, lambda c: c.update(projections_sha256=fingerprint("moved")))
    with pytest.raises(ValueError, match="Projected graphics"):
        retake.check(before, after, "sky")
    mutate(after, lambda c: c["inputs"].update(captions_sha256=fingerprint("spelling")))
    with pytest.raises(ValueError, match="finishing settings"):
        retake.check(before, after, "sky")
