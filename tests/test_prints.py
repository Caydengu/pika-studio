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
