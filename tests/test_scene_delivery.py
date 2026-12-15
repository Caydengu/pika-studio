"""Optional Blender integration test. Run with PIKA_TEST_BLENDER=1 and BLENDER set."""

import json
import os
from pathlib import Path
import shutil
import subprocess

from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "studio" / "scene_delivery.py"

BUILD = """
from pathlib import Path
import sys
import bpy
here = Path(__file__).parent
sys.path.insert(0,sys.argv[-1])
from blender import prepare
from scene_delivery import prepare_for_artist
shot = dict(id='test', kind='illustration', purpose='Relocation test',
            module='test', start=24, end=36, inputs=[])
recipe = dict(shot=shot, fps=24,size=[36,64],samples=1)
sc,_=prepare(recipe,'cpu')
bpy.ops.object.camera_add(location=(0,0,4))
sc.camera=bpy.context.object
sc.camera.keyframe_insert('location',frame=1)
sc.camera.location.x=1
sc.camera.keyframe_insert('location',frame=12)
sc.frame_set(1)
bpy.ops.mesh.primitive_plane_add(size=1)
plane=bpy.context.object
mat=bpy.data.materials.new("Paint")
mat.use_nodes=True
nodes=mat.node_tree.nodes
tex=nodes.new('ShaderNodeTexImage')
marker = 'raw-studio-directory-' * 6
folder = here/marker
folder.mkdir()
(here/'swatch.png').replace(folder/'swatch.png')
tex.image=bpy.data.images.load(str(folder/'swatch.png'))
mat.node_tree.links.new(tex.outputs[0],nodes['Principled BSDF'].inputs['Base Color'])
plane.data.materials.append(mat)
sc.world=bpy.data.worlds.new('Light')
sc.world.use_nodes=True
sc.render.filepath=str(here/'before.png')
bpy.ops.render.render(write_still=True)
sc.render.filepath='//renders/test_'
bpy.ops.file.pack_all()
source=bpy.data.texts.new('test.py')
source.write("raise RuntimeError('Source must stay passive')")
source.use_module=True
browsers=[sp.params for scr in bpy.data.screens for region in scr.areas for sp in region.spaces if sp.type=="FILE_BROWSER" and sp.params]
for params in browsers:
    params.directory=b"/guest/private-user-folder-never-export/"
info=prepare_for_artist(sc,recipe)
assert not source.use_module
assert sc.camera.location.x==0 and sc.frame_current==1
assert not info['rebuild_animation']
bpy.ops.wm.save_as_mainfile(filepath=str(here/'test.blend'),relative_remap=False,compress=False)
raw=(here/'test.blend').read_bytes()
assert b'private-user-folder' not in raw, 'File Browser leaked its start directory'
assert b'raw-studio-directory' not in raw, 'Packed image leaked its original source'
"""


@pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="Opt in to Blender subprocesses")
def test_move_without_source_folder(tmp_path):
    blender = shutil.which(os.getenv("BLENDER", "blender"))
    assert blender
    command = [
        blender,
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        "2",
        "--python-exit-code",
        "1",
        "-P",
    ]
    source = tmp_path / "source"
    source.mkdir()
    Image.new("RGB", (8, 8), (192, 84, 33)).save(source / "swatch.png")
    (source / "build.py").write_text(BUILD, encoding="utf8")
    subprocess.run([*command, source / "build.py", "--", SCRIPT.parent], check=True, timeout=120)
    moved = tmp_path / "isolated"
    moved.mkdir()
    blend = moved / "test.blend"
    (source / "test.blend").rename(blend)
    reference = tmp_path / "reference.png"
    (source / "before.png").rename(reference)
    shutil.rmtree(source)
    report = tmp_path / "check.json"
    check = [
        *command,
        SCRIPT,
        "--",
        blend,
        "--reference",
        reference,
        "--device",
        "cpu",
        "--report",
        report,
    ]
    subprocess.run(check, check=True, timeout=120)
    result = json.loads(report.read_text())
    assert result["verified"] and result["packed_images"] == ["//textures/swatch.png"]
    assert result["actions_after_open"] == 1 and result["opening_frame"] == 1
    assert result["start_in_master"] == 24 and result["verified_views"] > 0
    assert result["comparison"]["maximum"] <= 1 and result["texts"] == 2
    assert list(moved.iterdir()) == [blend]
    Image.new("RGB", (36, 64), (255, 255, 255)).save(reference)
    assert subprocess.run(check, timeout=120).returncode != 0
    assert json.loads(report.read_text())["verified"] is False


@pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="Opt in to Blender subprocesses")
def test_angular_coverage_survives_a_move(tmp_path):
    """Keep the two orientations, the photo composition and the film lens independent."""
    blender = shutil.which(os.getenv("BLENDER", "blender"))
    assert blender
    camera_script = SCRIPT.with_name("still_cameras.py")
    command = [
        blender,
        "-b",
        "--factory-startup",
        "--disable-autoexec",
        "-t",
        "2",
        "--python-exit-code",
        "1",
        "-P",
    ]

    source = tmp_path / "source"
    source.mkdir()
    Image.new("RGB", (8, 8), (192, 84, 33)).save(source / "swatch.png")
    (source / "build.py").write_text(BUILD, encoding="utf8")
    subprocess.run([*command, source / "build.py", "--", SCRIPT.parent], check=True, timeout=120)
    view = dict(
        id="wide",
        title="Full view",
        size=[96, 64],
        eye=[1, -1, 3],
        target=[0, 0, 0],
        lens=44,
        shift=[0, 0],
        fstop=8,
        samples=2,
    )
    alternate = dict(
        view,
        id="portrait",
        title="Tighter",
        size=[48, 72],
        eye=[1, -1, 1.5],
        lens=61,
        shift=[0.04, 0.025],
    )
    config = dict(title="A model", shot="test", notes="Use the two views.", views=[view, alternate])
    config_path = source / "poses.json"
    config_path.write_text(json.dumps(config))
    gallery = source / "views.blend"
    before = (source / "test.blend").read_bytes()
    build = [
        *command,
        camera_script,
        "--",
        source / "test.blend",
        "--build",
        config_path,
        "--output",
        gallery,
    ]
    subprocess.run(build, check=True, timeout=120)
    assert before == (source / "test.blend").read_bytes()
    assert subprocess.run(build, timeout=120).returncode != 0
    book = tmp_path / "relocated.blend"
    gallery.rename(book)
    shutil.rmtree(source)
    inspect = [*command, camera_script, "--", book]
    report = subprocess.run([*inspect, "--inspect"], text=True, capture_output=True, timeout=120)
    assert report.returncode == 0, report.stdout + report.stderr
    note = next(line for line in report.stdout.splitlines() if line.startswith("PIKA STILLS "))
    assert json.loads(note.removeprefix("PIKA STILLS "))["views"] == config
    for camera in config["views"]:
        photo = tmp_path / (camera["id"] + ".png")
        cmd = [*inspect, "--render", camera["id"], "--device", "cpu", "--output", photo]
        subprocess.run(cmd, check=True, timeout=120)
        with Image.open(photo) as im:
            assert im.size == tuple(camera["size"])
            assert im.convert("L").getextrema()[1] > 10
        assert photo.read_bytes()[24] == 16
    assert (
        subprocess.run(
            [*inspect, "--render", "unknown", "--output", tmp_path / "lost.png"], timeout=120
        ).returncode
        != 0
    )
    assert not (tmp_path / "lost.png").exists()
    from studio.prints import render
    from studio.project import digest

    out = tmp_path / "export" / "source.png"
    settings = render(book, "wide", out, "cpu", 53, 3)
    assert json.loads(out.with_suffix(".json").read_text())["print"]["sha256"] == digest(out)
    assert settings["view"]["backend"] == "CPU" and settings["view"]["samples"] == 3
    assert settings["scene_sha256"] == digest(book)
    assert settings["print"]["bits"] == 16 and list(settings["print"]["size"]) == [50, 33]
    with pytest.raises(ValueError, match="unused"):
        render(book, "wide", out, "cpu")
    lenses = tmp_path / "additional.json"
    row = dict(alternate, id="extra", title="Moving closer", eye=[1.7, -1, 1.4], size=[54, 96])
    lenses.write_text(json.dumps(dict(config, views=[row])))
    extra_out = tmp_path / "extra.png"
    other = render(book, "extra", extra_out, "cpu", lenses=lenses)
    assert other["view"]["pose"] == row and other["view"]["size"] == [54, 96]
    assert other["view"]["lenses_sha256"] == digest(lenses)
    assert other["scene_sha256"] == digest(book) == settings["scene_sha256"]
    assert extra_out.read_bytes()[24] == 16
    with pytest.raises(ValueError, match="single camera"):
        render(book, "wide", tmp_path / "wrong.png", "cpu", lenses=lenses)
