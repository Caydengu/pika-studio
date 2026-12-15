"""Opt in to tiny CPU-only Blender subprocesses with PIKA_TEST_BLENDER=1."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def _build(folder, mode):
    import bpy
    import numpy as np
    from mesh_bake import install_and_bake

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, 5
    mats = [bpy.data.materials.new(name) for name in ("Salt", "Water")]
    objects = []
    for name in ("Sea", "Spray", "Mist"):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(
            [(j % 4, j // 4, 0) for j in range(16)],
            [],
            [(j, j + 1, j + 5, j + 4) for j in range(12) if j % 4 < 3],
        )
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        for mat in mats:
            mesh.materials.append(mat)
        for j, face in enumerate(mesh.polygons):
            face.use_smooth = True
            face.material_index = j % 2
        objects.append(obj)
    sea, spray, mist = objects
    sea.data.attributes.new("foam", "FLOAT", "POINT")
    sea.data.attributes.new("surge_swash", "FLOAT_VECTOR", "POINT")
    uv = spray.data.uv_layers.new(name="Map")
    for i, loop in enumerate(uv.data):
        loop.uv = (i / 64, 1 - i / 64)
    offset = spray.modifiers.new("After recording", "DISPLACE")
    offset.direction = "Z"
    offset.strength = 4
    offset.mid_level = 0.5
    for f, hidden in ((1, False), (2, True), (4, False)):
        mist.hide_viewport = spray.hide_render = hidden
        mist.keyframe_insert("hide_viewport", frame=f)
        spray.keyframe_insert("hide_render", frame=f)
    called = []

    def update(sc, *args):
        t = sc.frame_current_final
        called.append(t)
        if t == 3 and mode == "error":
            raise RuntimeError("Deliberate handler failure")
        j = np.arange(16, dtype=np.float32)
        for k, obj in enumerate(objects):
            mesh = obj.data
            xyz = np.stack([j % 4, j // 4, j + t**2 + 100 * k], axis=1)
            mesh.attributes["position"].data.foreach_set("vector", xyz.ravel())
            if obj == sea:
                mesh.attributes["foam"].data.foreach_set("value", t - j)
                vectors = np.stack([j + t, t - j, j * t], axis=1)
                mesh.attributes["surge_swash"].data.foreach_set("vector", vectors.ravel())
            if t == 3 and mode == "topology":
                mesh.polygons[0].flip()
            mesh.update()

    def other(sc, *args):
        pass

    bpy.app.handlers.frame_change_pre.append(update)
    bpy.app.handlers.frame_change_post.append(other)
    update(scene)
    called.clear()
    path = folder / "shot.blend"
    if mode == "unsupported":
        sea.data.attributes.new("index_mask", "INT", "POINT")
    if mode != "build":
        try:
            install_and_bake(scene, objects, path)
        except (ValueError, RuntimeError) as exc:
            expected = {
                "unsupported": "Unsupported mesh attribute",
                "error": "callback failed",
                "topology": "Topology",
            }
            assert expected[mode] in str(exc), exc
            assert update in bpy.app.handlers.frame_change_pre
            assert not list(folder.glob("*.blend"))
            return
        raise AssertionError("Invalid input was accepted")
    from bake_artist import _shutter

    scene.render.engine = "CYCLES"
    scene.render.use_motion_blur = True
    mist.cycles.use_deform_motion = False
    shutter = _shutter(objects)
    assert shutter["Sea"] == dict(original_stack=[], original_setting=True, deformation=False)
    assert shutter["Spray"] == dict(original_stack=["DISPLACE"], original_setting=True, deformation=True)
    assert shutter["Mist"] == dict(original_stack=[], original_setting=False, deformation=False)
    rows = install_and_bake(scene, objects, path)
    assert called == [0, 1, 2, 3, 4, 5, 6, 1], called
    assert not bpy.app.handlers.frame_change_pre
    assert other in bpy.app.handlers.frame_change_post
    assert not bpy.context.selected_objects
    assert set(folder.iterdir()) == {path, folder / "cache"}
    assert rows[0]["attributes"] == {"foam": "FLOAT", "surge_swash": "FLOAT_VECTOR"}
    assert rows[1]["attributes"] == rows[2]["attributes"] == {}
    (folder / "rows.json").write_text(json.dumps(rows))
    (folder / "shutter.json").write_text(json.dumps(shutter))


def _verify(folder):
    import bpy

    bpy.ops.wm.open_mainfile(filepath=str(folder / "shot.blend"), use_scripts=False)
    scene = bpy.context.scene
    assert scene.frame_current_final == scene.frame_start == 1 and scene.frame_end == 5
    assert scene.render.fps == 24 and not bpy.app.handlers.frame_change_pre
    rows = json.loads((folder / "rows.json").read_text())
    from bake_artist import _check_shutter

    assert scene.render.use_motion_blur
    shutter = json.loads((folder / "shutter.json").read_text())
    for name, data in shutter.items():
        obj = scene.objects[name]
        _check_shutter(obj, data)
        previous = obj.cycles.use_deform_motion
        obj.cycles.use_deform_motion = not previous
        try:
            _check_shutter(obj, data)
        except ValueError as exc:
            assert "shutter" in str(exc)
        else:
            raise AssertionError("Changed shutter accepted")
        obj.cycles.use_deform_motion = previous
    assert [row["name"] for row in rows] == ["Sea", "Spray", "Mist"]
    for k, row in enumerate(rows):
        obj = scene.objects[row["name"]]
        assert obj.data.name == row["mesh"] and obj.data.vertices[0].co.z == 100 * k + 1
        mod = obj.modifiers[0]
        assert mod.name == row["modifier"]
        assert mod.bake_directory == row["directory"] == f"//cache/{k:04d}"
        assert mod.bakes[0].bake_id == row["bake_id"]
        assert row["first"] == 0 and row["last"] == 6
        assert [row[key] for key in ("vertices", "edges", "loops", "polygons")] == [16, 24, 36, 9]
        root = folder / row["directory"][2:] / str(row["bake_id"])
        assert len(list((root / "meta").glob("*.json"))) == 7
    mist = scene.objects["Mist"]
    for t in range(1, 6):
        scene.frame_set(t)
        assert mist.hide_viewport == scene.objects["Spray"].hide_render == (2 <= t < 4)
    mist.animation_data.action.fcurves.find("hide_viewport").mute = True
    mist.hide_viewport = False
    for t in (0, 0.5, 1, 1.25, 4.5, 3, 2, 2.5, 4, 3.75, 5, 5.5, 6, 0, 1, 3.5):
        scene.frame_set(int(t), subframe=t - int(t))
        graph = bpy.context.evaluated_depsgraph_get()
        z = int(t) ** 2 + (t - int(t)) * (2 * int(t) + 1)
        for k, row in enumerate(rows):
            mesh = scene.objects[row["name"]].evaluated_get(graph).data
            assert len(mesh.vertices) == 16 and len(mesh.polygons) == 9
            assert [m.name for m in mesh.materials] == ["Salt", "Water"]
            assert all(p.use_smooth and p.material_index == p.index % 2 for p in mesh.polygons)
            if k == 1:
                for j, loop in enumerate(mesh.uv_layers["Map"].data):
                    assert tuple(loop.uv) == (j / 64, 1 - j / 64)
            for j, vertex in enumerate(mesh.vertices):
                expected = (j % 4, j // 4, j + z + 100 * k + (2 if k == 1 else 0))
                assert tuple(vertex.co) == expected, (row, t, j, tuple(vertex.co), expected)
                if k == 0:
                    assert mesh.attributes["foam"].data[j].value == t - j
                    assert tuple(mesh.attributes["surge_swash"].data[j].vector) == (j + t, t - j, j * t)


if __name__ == "__main__":
    mode, folder = sys.argv[-2:]
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "studio"))
    if mode == "verify":
        _verify(Path(folder))
    else:
        _build(Path(folder), mode)
else:
    import pytest

    @pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="Opt in to Blender subprocesses")
    @pytest.mark.parametrize("mode", ["build", "unsupported", "error", "topology"])
    def test_mesh_bake(tmp_path, mode):
        blender = shutil.which(os.getenv("BLENDER", "blender"))
        assert blender
        cmd = [
            blender,
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "-t",
            "2",
            "--python-exit-code",
            "11",
            "-P",
            __file__,
            "--",
        ]
        source = tmp_path / "original"
        source.mkdir()
        subprocess.run([*cmd, mode, source], check=True, timeout=60)
        if mode == "build":
            moved = source.rename(tmp_path / "relocated")
            subprocess.run([*cmd, "verify", moved], check=True, timeout=60)
