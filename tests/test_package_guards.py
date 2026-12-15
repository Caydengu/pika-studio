"""No Blender process or C++ toolchain required."""

from PIL import Image
import pytest

from studio import backends, renderer
from studio.project import Episode, Shot, digest, fingerprint, read, write


@pytest.fixture
def studio(tmp_path, monkeypatch):
    ep = Episode("habakkuk", build_root=tmp_path)
    ep.home = tmp_path / "episode"
    ep.width, ep.height = 12, 16
    code = ep.home / "scenes"
    (code / "swell").mkdir(parents=True)
    (code / "swell/sea.cpp").write_text("source")
    (code / "example.py").write_text("example")
    driver = tmp_path / "blender.py"
    driver.write_text("driver")
    delivery = tmp_path / "scene_delivery.py"
    delivery.write_text("artist")
    monkeypatch.setattr(renderer, "ROOT", tmp_path)
    monkeypatch.setattr(renderer, "DRIVER", driver)
    monkeypatch.setattr(renderer, "DELIVERY", delivery)
    monkeypatch.setattr(renderer, "executable", lambda name: name)
    monkeypatch.delenv("SWELL_CACHE", raising=False)
    shot = Shot("still", "example", 0, 1, "Study", "proposal", [])
    calls = []

    def simulate(cmd, env, log, affected):
        job = read(cmd[-1])
        calls.append(job)
        if job["save"]:
            (log.parent / "still.blend").write_bytes(b"B" * 11000)
        for n in job["frames"]:
            assert not (log.parent / f".{n:04d}.part.png").exists()
            Image.new("RGB", ep.size(100)).save(log.parent / f"{n:04d}.png")

    monkeypatch.setattr(renderer, "run_blender", simulate)
    return ep, shot, calls


@pytest.mark.parametrize(
    "damage", ["empty", "edited", "missing", "receipt", "recipe", "stage_recipe", "delivery"]
)
def test_rebuild_package_only(studio, damage):
    ep, shot, calls = studio
    stage = renderer.render(ep, shot, blend=True)
    scene = stage / "still.blend"
    receipt = stage / "still.blend.json"
    info = read(receipt)
    assert info["sha256"] == digest(scene)
    assert info["recipe_sha256"] == fingerprint(renderer.recipe(ep, shot, 100))
    assert info["scene_delivery_sha256"] == digest(renderer.DELIVERY)
    renderer.render(ep, shot, blend=True)
    assert len(calls) == 1
    if damage == "empty":
        scene.write_bytes(b"")
    elif damage == "edited":
        scene.write_bytes(b"E" * 11000)
    elif damage == "missing":
        receipt.unlink()
    elif damage == "receipt":
        receipt.write_bytes(b"{")
    elif damage == "stage_recipe":
        write(stage / "recipe.json", {})
    elif damage == "recipe":
        write(receipt, dict(info, recipe_sha256="another"))
    else:
        renderer.DELIVERY.write_text("new artist notes")
    assert renderer.render(ep, shot, blend=True) == stage
    assert len(calls) == 2 and calls[-1]["save"] and calls[-1]["frames"] == []
    assert read(receipt)["scene_delivery_sha256"] == digest(renderer.DELIVERY)
    assert read(receipt)["sha256"] == digest(scene)
    if damage == "edited":
        assert next(stage.glob("superseded-*/still.blend")).read_bytes() == b"E" * 11000


@pytest.mark.parametrize("failure", ["interruption", "no_save", "changed_delivery", "bad_png"])
def test_failed_force_never_certifies_output(studio, monkeypatch, failure):
    ep, shot, calls = studio
    stage = renderer.render(ep, shot, blend=True)
    receipt = stage / "still.blend.json"
    scene = stage / "still.blend"

    def fail(*args):
        assert not receipt.exists() and not scene.exists()
        if failure == "no_save":
            return
        scene.write_bytes(b"X" * 12000)
        if failure == "interruption":
            raise RuntimeError("interrupted")
        if failure == "changed_delivery":
            renderer.DELIVERY.write_text("changed")
        if failure == "bad_png":
            (stage / "0001.png").write_bytes(b"")

    with monkeypatch.context() as patch:
        patch.setattr(renderer, "run_blender", fail)
        with pytest.raises(
            (RuntimeError, ValueError), match="interrupted|Missing packed|delivery changed|Damaged frame"
        ):
            renderer.render(ep, shot, blend=True, force=True)
    assert not receipt.exists()
    renderer.render(ep, shot, blend=True)
    assert calls[-1]["save"] and calls[-1]["frames"] == ([1] if failure == "bad_png" else [])
    assert read(receipt)["sha256"] == digest(scene)


def test_frame_retry_discards_old_partial_without_touching_package(studio):
    ep, shot, calls = studio
    stage = renderer.render(ep, shot, frames="none", blend=True)
    (stage / ".0001.part.png").write_bytes(b"partial")
    renderer.render(ep, shot, blend=True)
    assert calls[-1]["frames"] == [1] and not calls[-1]["save"]


def test_only_swell_uses_backend_in_recipe(studio, monkeypatch):
    ep, still, _ = studio
    ocean = Shot("water", "example", 0, 1, "Study", "proposal", ["scenes/swell"])
    monkeypatch.setattr(backends.sys, "platform", "linux")
    expected = renderer.recipe(ep, still, 100)
    linux = renderer.folder(ep, ocean, 100)
    assert "ocean_backend" not in expected
    assert renderer.recipe(ep, ocean, 100)["ocean_backend"] == "swell"
    monkeypatch.setattr(backends.sys, "platform", "darwin")
    assert renderer.recipe(ep, still, 100) == expected
    assert renderer.folder(ep, ocean, 100) != linux
    assert renderer.recipe(ep, ocean, 100)["ocean_backend"] == "native"


def test_compiler_needed_only_for_cold_linux_launch(studio, monkeypatch):
    ep, shot, calls = studio
    shot.inputs.append("scenes/swell")
    monkeypatch.setenv("CXX", "missing-compiler")
    monkeypatch.setattr(backends.sys, "platform", "darwin")
    renderer.render(ep, shot)
    monkeypatch.setattr(backends.sys, "platform", "linux")
    with pytest.raises(FileNotFoundError, match="missing-compiler.*CXX.*OpenMP"):
        renderer.render(ep, shot)
    assert len(calls) == 1
    cache = ep.path("custom")
    cache.mkdir(mode=0o700)
    monkeypatch.setenv("SWELL_CACHE", str(cache))
    # Key for fixture source 'source' and CXX='missing-compiler', per swell._library().
    binary = cache / "swell-5b7a7d92fb1876e43ca8.so"
    binary.write_bytes(b"dummy")
    renderer.render(ep, shot)
    assert len(calls) == 2
    binary.unlink()
    renderer.render(ep, shot)
    assert len(calls) == 2
