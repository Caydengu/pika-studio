"""A failed print must stop before a publication file or receipt appears."""

import json
from pathlib import Path

from PIL import Image
import pytest

from studio import prints


@pytest.mark.parametrize(
    "error", ["camera", "scale", "samples", "depth", "device", "scene", "missing", "extra", "fault"]
)
def test_publication_stops_on_bad_print(tmp_path, monkeypatch, error):
    scene = tmp_path / "Set.blend"
    scene.write_bytes(b"initial")
    out = tmp_path / "sunrise.png"
    monkeypatch.setattr(prints, "executable", lambda _: "blender")

    def fake(command, env, log, affected):
        (raw,) = affected
        assert "--disable-autoexec" in command
        assert str(raw) == command[command.index("--output") + 1]
        Image.new("RGB", (64, 48), (50, 129, 198)).save(raw)
        data = dict(camera="side", size=[64, 48], scale=100, samples=6, backend="CPU")
        if error == "fault":
            raise RuntimeError("SVM stack")
        if error == "scene":
            scene.write_bytes(b"changed")
        if error in ("camera", "scale", "samples"):
            data[error] = "changed"
        if error == "device":
            data["backend"] = "OPTIX"
        message = "PIKA PRINT " + json.dumps(data) + "\n"
        Path(log).write_text(message * {"missing": 0, "extra": 2}.get(error, 1))

    monkeypatch.setattr(prints, "run_blender", fake)
    with pytest.raises((ValueError, RuntimeError), match="settings|depth|Set changed|SVM stack"):
        prints.render(scene, "side", out, "cpu", 100, 6)
    assert not out.exists() and not out.with_suffix(".json").exists()
    assert not list(tmp_path.glob("plate-*"))


@pytest.mark.parametrize(
    "file,name,percent,samples",
    [
        ("test.jpg", "side", 100, 4),
        ("test.png", "../side", 100, 4),
        ("test.png", "side", True, 4),
        ("test.png", "side", 30, 0),
    ],
)
def test_bad_print_arguments(tmp_path, file, name, percent, samples):
    scene = tmp_path / "Set.blend"
    scene.touch()
    with pytest.raises(ValueError):
        prints.render(scene, name, tmp_path / file, scale=percent, samples=samples)


@pytest.mark.parametrize("fault", ["list", "pose", "size", "samples", "selected", "omitted"])
def test_lens_list_is_bound_to_one_view(tmp_path, monkeypatch, fault):
    scene = tmp_path / "book.blend"
    scene.write_bytes(b"Scene")
    dest = tmp_path / "portrait.png"
    lenses = tmp_path / "camera.json"
    row = dict(id="portrait", size=[2160, 3840], samples=126, lens=36)
    lenses.write_text(json.dumps(dict(views=[row])))
    monkeypatch.setattr(prints, "executable", lambda _: "blender")

    def wrong(command, env, log, affected):
        assert command[command.index("--lenses") + 1] == str(lenses)
        data = dict(
            camera="portrait",
            size=[540, 960],
            scale=25,
            samples=126,
            backend="CPU",
            lenses_sha256=prints.digest(lenses),
            pose=row.copy(),
        )
        if fault == "list":
            lenses.write_text(json.dumps(dict(views=[row | dict(lens=37)])))
        elif fault == "pose":
            data["pose"]["lens"] = 50
        elif fault == "size":
            data["size"] = [2160, 3840]
        elif fault == "samples":
            data["samples"] = 12
        elif fault == "omitted":
            data.pop("pose")
        else:
            raise AssertionError("The unknown camera should be rejected before Blender")
        Path(log).write_text("PIKA PRINT " + json.dumps(data) + "\n")

    monkeypatch.setattr(prints, "run_blender", wrong)
    with pytest.raises(ValueError, match="camera"):
        prints.render(
            scene, "other" if fault == "selected" else "portrait", dest, "cpu", 25, lenses=lenses
        )
    assert not dest.exists() and not dest.with_suffix(".json").exists()
